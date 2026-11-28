"""파일 중요도 = wT·T + wR·R + wL·L (SPEC 3.5, 결정 9~11, 4).

T: 파일 종류 점수, R: 최근성 점수(수정·열람 중 높은 값), L: 저장 위치 점수. 모두 10~100점.
"""
import os
import unicodedata
from dataclasses import dataclass

from storage_greedy.hashtable import FileInfo

W_T, W_R, W_L = 0.5, 0.3, 0.2

# 파일 종류표 (결정 10): 분류 이름, 점수, 확장자
_TYPES = [
    ("개인 문서", 100, ".docx .hwp .pdf .xlsx .pptx .txt .md"),
    ("사진", 90, ".jpg .jpeg .png .heic .gif"),
    ("영상", 90, ".mp4 .mov .avi .mkv"),
    ("소스 코드", 80, ".py .c .java .ipynb .js"),
    ("음악", 60, ".mp3 .m4a .flac .wav"),
    ("압축 파일", 40, ".zip .7z .rar .tar .gz"),
    ("설치 파일", 20, ".dmg .pkg .exe .msi .apk"),
    ("임시·캐시", 10, ".tmp .cache .log .part .crdownload"),
]
_TYPE_BY_EXT = {ext: (name, score) for name, score, exts in _TYPES for ext in exts.split()}
_OTHER = ("기타", 50)

# 저장 위치표 (결정 10): 폴더 이름(소문자) → 점수. 표에 없으면 50.
_LOCATIONS = [
    (100, "documents pictures movies 문서 사진 비디오"),
    (80, "desktop 바탕화면"),
    (30, "downloads 다운로드"),
    (10, "tmp temp cache caches .cache"),
]
_LOCATION_BY_NAME = {name: score for score, names in _LOCATIONS for name in names.split()}

# 최근성표 (결정 4): 경과 일수 상한(이내) → 점수, 365일 초과는 10
_RECENCY = [(7, 100), (30, 80), (90, 60), (180, 40), (365, 20)]


@dataclass(frozen=True)
class Importance:
    """중요도 합계와 항목별 점수."""

    total: float
    t: int
    r: int
    l: int


def category_of(ext: str) -> str:
    """확장자의 분류 이름 (표에 없으면 '기타')."""
    return _TYPE_BY_EXT.get(ext.lower(), _OTHER)[0]


def type_score(ext: str) -> int:
    """파일 종류 점수 T."""
    return _TYPE_BY_EXT.get(ext.lower(), _OTHER)[1]


def location_score(path: str, root: str) -> int:
    """저장 위치 점수 L. 루트 폴더 이름과 루트 아래 폴더들만 보고, 가장 깊은 일치를 따른다."""
    relative_dir = os.path.relpath(os.path.dirname(path), root)
    names = [os.path.basename(os.path.normpath(root))]
    if relative_dir != ".":
        names += relative_dir.split(os.sep)
    for name in reversed(names):
        score = _LOCATION_BY_NAME.get(unicodedata.normalize("NFC", name).lower())  # macOS는 한글을 NFD로 저장
        if score is not None:
            return score
    return 50


def _days_score(days: float) -> int:
    """경과 일수 하나의 최근성 점수."""
    for limit, score in _RECENCY:
        if days <= limit:
            return score
    return 10


def recency_score(mtime: float, atime: float, now: float) -> int:
    """수정 시각과 열람 시각 점수 중 높은 값 (결정 4)."""
    return max(_days_score((now - mtime) / 86400), _days_score((now - atime) / 86400))


def importance(info: FileInfo, root: str, now: float) -> Importance:
    """파일 하나의 중요도를 계산한다."""
    t = type_score(info.ext)
    r = recency_score(info.mtime, info.atime, now)
    l = location_score(info.path, root)
    return Importance(W_T * t + W_R * r + W_L * l, t, r, l)
