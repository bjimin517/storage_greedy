"""폴더를 명시적 스택으로 스캔해 트리와 파일 해시 테이블을 만든다 (SPEC 3.1, 3.2).

os.walk 같은 순회 함수 대신 os.scandir로 한 폴더씩 읽고, 하위 폴더는 직접 스택에 넣는다.
"""
import os
from dataclasses import dataclass, field

from storage_greedy.hashtable import FileInfo, FileTable
from storage_greedy.tree import Node, add_child, compute_sizes

# 분석 제외 규칙의 알려진 시스템 이름 (결정 12). 시스템 파일을 정확히 판별한다는 뜻은 아니다.
EXCLUDED_NAMES = frozenset({
    ".DS_Store", "Thumbs.db", "desktop.ini", "$RECYCLE.BIN",
    "System Volume Information", "Library", "AppData",
})


@dataclass
class ScanIssue:
    """읽지 못한 항목: 경로와 이유('권한 없음', '사라짐', '읽기 오류', '지문 계산 실패')."""

    path: str
    reason: str


@dataclass
class ExcludedEntry:
    """분석 제외 규칙으로 건너뛴 항목 (크기는 재지 않는다)."""

    path: str
    parent: str
    is_dir: bool


@dataclass
class ScanResult:
    """스캔 결과: 트리 루트, 파일 해시 테이블, 읽지 못한 항목, 존재하지 않는 보호 경로."""

    root: Node
    files: FileTable
    issues: list[ScanIssue] = field(default_factory=list)
    missing_protect: list[str] = field(default_factory=list)
    unmatched_protect: list[str] = field(default_factory=list)
    excluded: list[ExcludedEntry] = field(default_factory=list)


def is_excluded(name: str) -> bool:
    """분석에서 뺄 이름인지: 숨김 항목('.cache'는 예외)과 알려진 시스템 이름."""
    if name == ".cache":
        return False
    return name.startswith(".") or name in EXCLUDED_NAMES


def reason_of(error: OSError) -> str:
    """OS 오류를 사용자에게 보여 줄 이유로 바꾼다."""
    if isinstance(error, PermissionError):
        return "권한 없음"
    if isinstance(error, FileNotFoundError):
        return "사라짐"
    return "읽기 오류"


def _identity(st: os.stat_result) -> tuple[int, int]:
    """파일 시스템 안에서 항목을 하나로 가리키는 (장치 번호, inode 번호)."""
    return st.st_dev, st.st_ino


def scan(root: str, protect: list[str]) -> ScanResult:
    """root 아래를 스캔한다. 심볼릭 링크는 따라가지 않고, 읽기 오류는 건너뛰고 기록한다."""
    root_path = os.path.realpath(root)
    # 보호 경로는 문자열이 아니라 (장치, inode)로 찾는다. 대소문자나 한글 NFC/NFD 표기가 달라도
    # 같은 폴더·파일이면 같은 번호라서, 입력한 표기와 디스크에 저장된 표기가 달라도 보호된다.
    protect_ids: dict[tuple[int, int], str] = {}
    missing: list[str] = []
    for p in protect:
        try:
            protect_ids[_identity(os.stat(p, follow_symlinks=True))] = p
        except OSError:
            missing.append(p)
    matched: set[tuple[int, int]] = set()

    def is_protected(st: os.stat_result, parent_protected: bool) -> bool:
        """부모가 보호되었거나 자신이 보호 목록에 있으면 보호."""
        ident = _identity(st)
        if ident in protect_ids:
            matched.add(ident)
            return True
        return parent_protected

    root_node = Node(os.path.basename(root_path) or root_path, root_path, True)
    result = ScanResult(root_node, FileTable(), [], missing)
    # 루트 자신이나 루트를 감싸는 상위 폴더가 보호되어 있으면 전체가 보호된다 (위로 올라가며 확인)
    root_protected = False
    current = root_path
    while True:
        root_protected = is_protected(os.stat(current), root_protected)
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    stack: list[tuple[Node, bool]] = [(root_node, root_protected)]  # (폴더 노드, 보호 여부)
    while stack:
        folder, folder_protected = stack.pop()
        try:
            with os.scandir(folder.path) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError as error:
            result.issues.append(ScanIssue(folder.path, reason_of(error)))
            if folder.parent is not None:
                folder.parent.children.remove(folder)
            continue
        for entry in entries:
            if is_excluded(entry.name):
                result.excluded.append(ExcludedEntry(entry.path, folder.path, entry.is_dir(follow_symlinks=False)))
                continue
            try:
                if entry.is_symlink():
                    continue
                st = entry.stat(follow_symlinks=False)
                protected = is_protected(st, folder_protected)
                if entry.is_dir(follow_symlinks=False):
                    child = Node(entry.name, entry.path, True)
                    add_child(folder, child)
                    stack.append((child, protected))
                    continue
            except OSError as error:
                result.issues.append(ScanIssue(entry.path, reason_of(error)))
                continue
            add_child(folder, Node(entry.name, entry.path, False, st.st_size))
            ext = os.path.splitext(entry.name)[1].lower()
            result.files.add(FileInfo(entry.path, st.st_size, ext, st.st_mtime, st.st_atime, protected))
    result.unmatched_protect = [p for ident, p in protect_ids.items() if ident not in matched]
    compute_sizes(root_node)
    return result
