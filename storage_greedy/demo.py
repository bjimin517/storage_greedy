"""시연용 데모 폴더 생성기. 브라우저의 가상 폴더나 테스트 폴더에만 쓴다 (사용자 실제 폴더에 쓰지 않는다).

SPEC의 모든 경우가 들어간다: 중복(보존·사본), 보호 폴더, 유사 사진 묶음, 오래된 설치 파일,
캐시 폴더, 분석 제외(숨김·.DS_Store), 크기 0 파일, 특수문자 이름, 읽기 실패(권한 막음),
검사 중 변경(시뮬레이션).
"""
import os
from dataclasses import dataclass

DAY = 86400
DEMO_TARGET_HINT = 2 * 1024**2  # 처음 보여 줄 목표 용량: 2MB

# (상대 경로, 크기, 경과 일수, 내용 묶음 이름) — 묶음 이름이 같으면 내용이 같다(중복)
# 경과 일수는 최근성 구간 경계(7·30·90·180·365일)에 걸치지 않게 정한다 (시각 오차로 점수가 바뀌지 않도록).
_FILES = [
    ("Documents/보고서.pdf", 300_000, 20, "report"),
    ("Downloads/보고서.pdf", 300_000, 20, "report"),
    ("Documents/과제.hwp", 120_000, 3, None),
    ("Documents/중요/계약서.docx", 500_000, 10, None),
    ("Downloads/setup.dmg", 1_500_000, 400, None),
    ("Downloads/old.zip", 800_000, 200, None),
    ("Downloads/잠김.bin", 800_000, 25, None),          # old.zip과 크기가 같아 해시를 계산하려다 읽기 실패
    ("Music/노래.mp3", 400_000, 60, None),
    (".cache/thumb.tmp", 200_000, 5, None),
    ('Desktop/<b>&"메모".txt', 3_000, 1, None),
    ("Downloads/작업중.log", 50_000, 0, "worklog"),
    ("Desktop/작업중.log", 50_000, 0, "worklog"),     # 검사 중 변경 시뮬레이션 대상
    ("empty.txt", 0, 2, None),
    (".hidden/secret.txt", 1_000, 2, None),            # 분석 제외 (숨김 폴더)
    (".DS_Store", 6_000, 2, None),                     # 분석 제외 (시스템 이름)
]


@dataclass
class DemoInfo:
    """만든 데모 폴더 정보: 루트, 보호 경로, 검사 중 변경을 시뮬레이션할 경로."""

    root: str
    protect: list[str]
    simulate_change: list[str]


def _content(key: str, size: int) -> bytes:
    """key로 정해지는 size 바이트 내용 (같은 key면 같은 내용)."""
    seed = (key + "|").encode("utf-8")
    return (seed * (size // len(seed) + 1))[:size]


def _write(path: str, data: bytes, age_days: float, now: float) -> None:
    """파일을 쓰고 수정·열람 시각을 now - age_days로 맞춘다."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        os.chmod(path, 0o644)  # 데모를 다시 만들 때 이전에 잠근 파일도 덮어쓸 수 있게
    with open(path, "wb") as f:
        f.write(data)
    t = int((now - age_days * DAY) * 1e9)
    os.utime(path, ns=(t, t))


def _write_photos(root: str, now: float) -> None:
    """같은 그림의 원본(800×800)과, 가장자리를 조금 잘라 줄인 사본(200×200)을 만든다 (Pillow가 있을 때만).

    살짝 잘라서 지문 거리가 0이 아닌 작은 값이 되게 한다 (발표 화면에서 다른 비트가 보이도록).
    """
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    img = Image.new("RGB", (800, 800), (235, 228, 210))
    draw = ImageDraw.Draw(img)
    draw.rectangle([80, 420, 720, 760], fill=(70, 120, 80))      # 들판
    draw.ellipse([520, 90, 700, 270], fill=(240, 190, 60))       # 해
    draw.polygon([(120, 420), (330, 160), (540, 420)], fill=(110, 110, 140))  # 산
    for rel, size, age in [("Pictures/사진.png", 800, 15), ("Downloads/사진_작게.png", 200, 85)]:
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        (img if size == 800 else img.crop((10, 10, 790, 790)).resize((size, size))).save(path)
        t = int((now - age * DAY) * 1e9)
        os.utime(path, ns=(t, t))


def make_demo(root: str, now: float) -> DemoInfo:
    """root 아래에 데모 폴더를 만든다. root가 이미 있으면 그 안에 덮어쓴다."""
    for rel, size, age, key in _FILES:
        _write(os.path.join(root, rel), _content(key or rel, size), age, now)
    _write_photos(root, now)
    os.chmod(os.path.join(root, "Downloads", "잠김.bin"), 0)   # 읽기 실패 시연: 읽기 권한을 막는다
    return DemoInfo(root, [os.path.join(root, "Documents", "중요")],
                    [os.path.join(root, "Desktop", "작업중.log")])
