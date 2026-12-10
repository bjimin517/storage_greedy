"""유사 사진 탐지 (SPEC 3.4, 결정 13·14·26).

Pillow는 '열기 → 9×8 축소 → 흑백 변환'과 해상도 읽기에만 쓴다.
dHash 비트 계산, 해밍 거리, 그리디 묶기는 직접 구현한다.
"""
import importlib
import sys
from dataclasses import dataclass, field
from typing import Callable

from storage_greedy import fileio
from storage_greedy.duplicates import Changed
from storage_greedy.hashtable import FileInfo, FileTable
from storage_greedy.importance import category_of
from storage_greedy.scan import ScanIssue, reason_of

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:  # Pillow가 없으면 유사 사진 탐지만 건너뛴다
    Image = None
    PIL_AVAILABLE = False


def _run_pip(cmd: list[str]) -> int:
    """pip 설치 명령을 실행하고 종료 코드를 돌려준다."""
    import subprocess   # 설치할 때만 불러온다 (브라우저 시각화 페이지에서는 쓰지 않음)
    return subprocess.run(cmd).returncode


def offer_pillow_install(ask: Callable[[str], str] = input, run: Callable[[list[str]], int] | None = None) -> bool:
    """Pillow가 없으면 설치할지 묻고, 동의하면 pip로 설치한 뒤 다시 불러온다. 쓸 수 있게 되면 True.

    사용자의 동의 없이는 설치하지 않는다. 거절·입력 없음·설치 실패면 유사 사진 탐지만 건너뛴다.
    """
    global Image, PIL_AVAILABLE
    if PIL_AVAILABLE:
        return True
    try:
        answer = ask("유사 사진 탐지에 필요한 Pillow가 설치되어 있지 않습니다. 지금 설치할까요? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        return False
    if answer.strip().lower() not in ("y", "yes", "예", "네"):
        return False
    cmd = [sys.executable, "-m", "pip", "install", "pillow"]
    print("Pillow 설치 중: " + " ".join(cmd), flush=True)
    if (run or _run_pip)(cmd) != 0:
        print("Pillow를 설치하지 못했습니다. 유사 사진 탐지를 건너뜁니다.", file=sys.stderr)
        return False
    importlib.invalidate_caches()   # 방금 설치한 패키지를 찾을 수 있게 import 캐시를 비운다
    try:
        from PIL import Image as loaded
    except ImportError:
        print("Pillow를 설치하지 못했습니다. 유사 사진 탐지를 건너뜁니다.", file=sys.stderr)
        return False
    Image, PIL_AVAILABLE = loaded, True
    return True

DEFAULT_T = 14  # 해밍 거리 임계값: 합성 이미지 실험으로 정한 값 (결정 13, experiments/exp_dhash_threshold.py)


@dataclass
class SimilarGroup:
    """유사 사진 묶음: 대표 사진과 나머지 사진들의 (경로, 대표와의 거리)."""

    rep: str
    members: list[tuple[str, int]]


@dataclass
class SimilarResult:
    """유사 묶음, 검사 중 바뀐 사진, 지문을 못 만든 사진, Pillow가 없어 건너뛰었는지."""

    groups: list[SimilarGroup] = field(default_factory=list)
    changed: list[Changed] = field(default_factory=list)
    failed: list[ScanIssue] = field(default_factory=list)
    skipped: bool = False
    hashes: dict[str, int] = field(default_factory=dict)  # 지문을 만든 사진 경로 → dHash


def dhash(path: str) -> int:
    """64비트 dHash: 9×8 흑백으로 줄인 뒤, 각 행에서 왼쪽 픽셀이 오른쪽보다 밝으면 1."""
    with Image.open(path) as img:
        small = img.convert("L").resize((9, 8))
    pixel = small.load()  # pixel[x, y]: 밝기 0~255
    bits = 0
    for row in range(8):
        for col in range(8):
            left = pixel[col, row]
            right = pixel[col + 1, row]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def pixel_count(path: str) -> int:
    """이미지의 가로 × 세로 픽셀 수."""
    with Image.open(path) as img:
        width, height = img.size
    return width * height


def hamming(a: int, b: int) -> int:
    """두 지문에서 다른 비트 수. x & (x-1)로 가장 낮은 1비트를 하나씩 지우며 센다."""
    x = a ^ b
    count = 0
    while x:
        x &= x - 1
        count += 1
    return count


def group_similar(paths: list[str], hashes: dict[str, int],
                  priority: Callable[[str], tuple], T: int) -> list[SimilarGroup]:
    """그리디 묶기: 우선순위 순으로 대표를 뽑고, 대표와 거리 ≤ T인 미배정 사진을 넣는다."""
    order = sorted(paths, key=priority)
    assigned: set[str] = set()
    groups = []
    for rep in order:
        if rep in assigned:
            continue
        assigned.add(rep)
        members = []
        for other in order:
            if other in assigned:
                continue
            d = hamming(hashes[rep], hashes[other])
            if d <= T:
                members.append((other, d))
                assigned.add(other)
        if members:
            groups.append(SimilarGroup(rep, sorted(members)))
    return groups


def _fingerprint(path: str) -> tuple[int, int]:
    """(dHash, 픽셀 수)."""
    return dhash(path), pixel_count(path)


def find_similar(files: FileTable, imp: Callable[[str], float], exclude: set[str],
                 T: int = DEFAULT_T) -> SimilarResult:
    """사진 파일들의 지문을 만들고 유사 묶음을 찾는다. exclude(중복 사본·검사 중 변경)는 보지 않는다."""
    if not PIL_AVAILABLE:
        return SimilarResult(skipped=True)
    result = SimilarResult()
    photos: list[FileInfo] = sorted(
        (f for f in files.values()
         if category_of(f.ext) == "사진" and f.size > 0 and f.path not in exclude),
        key=lambda f: f.path)
    hashes: dict[str, int] = {}
    pixels: dict[str, int] = {}
    for info in photos:
        try:
            hashes[info.path], pixels[info.path] = fileio.checked(info.path, _fingerprint)
        except fileio.ChangedDuringCheck as error:
            result.changed.append(Changed(info.path, error.what))
        except (PermissionError, FileNotFoundError) as error:
            # 파일 자체를 읽을 수 없음: 삭제 후보에서도 뺀다 (결정 24)
            result.failed.append(ScanIssue(info.path, reason_of(error)))
        except (OSError, ValueError, Image.DecompressionBombError):
            # 파일은 읽히지만 이미지로 해석할 수 없음: 유사 판정에서만 빠지고 일반 후보로는 남는다
            result.failed.append(ScanIssue(info.path, "지문 계산 실패"))

    def priority(path: str) -> tuple:
        """대표 우선순위: 보호 → 해상도 큰 순 → 중요도 높은 순 → 최근 → 경로순."""
        info = files.get(path)
        return (not info.protected, -pixels[path], -imp(path), -max(info.mtime, info.atime), path)

    result.hashes = hashes
    result.groups = group_similar(list(hashes), hashes, priority, T)
    return result
