"""파일 내용 읽기와 '검사 중 변경' 확인 (결정 28)."""
import hashlib
import os
from typing import Callable, TypeVar

T = TypeVar("T")
CHUNK = 1 << 20  # 한 번에 읽는 크기: 1MiB


class ChangedDuringCheck(Exception):
    """검사하는 동안 파일의 크기나 수정 시각이 바뀌었다."""

    def __init__(self, path: str, what: str) -> None:
        """바뀐 파일 경로와 바뀐 항목('크기', '수정 시각', '크기, 수정 시각')."""
        super().__init__(f"{path}: 검사 중 {what} 변경")
        self.path = path
        self.what = what


def stat_sig(path: str) -> tuple[int, int]:
    """파일의 (크기, 수정 시각 나노초)."""
    st = os.stat(path, follow_symlinks=False)
    return st.st_size, st.st_mtime_ns


def checked(path: str, fn: Callable[[str], T]) -> T:
    """fn(path)를 실행하되, 직전과 직후의 크기·수정 시각이 다르면 ChangedDuringCheck를 낸다."""
    before = stat_sig(path)
    result = fn(path)
    after = stat_sig(path)
    changed = [name for name, a, b in zip(("크기", "수정 시각"), before, after) if a != b]
    if changed:
        raise ChangedDuringCheck(path, ", ".join(changed))
    return result


def sha256_file(path: str) -> str:
    """파일 내용의 SHA-256 해시값 (1MiB씩 읽는다)."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
