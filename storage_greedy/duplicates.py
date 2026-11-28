"""중복 파일 탐지 (SPEC 3.3): 크기로 묶고 → 같은 크기끼리 내용 해시 비교 → 남길 파일 결정."""
import os
from dataclasses import dataclass, field
from typing import Callable

from storage_greedy import fileio
from storage_greedy.hashtable import FileInfo, FileTable
from storage_greedy.scan import ScanIssue, reason_of


@dataclass
class Changed:
    """검사 중 바뀐 파일과 바뀐 항목."""

    path: str
    what: str


@dataclass
class DupResult:
    """중복 그룹, 보존 파일(dup_keeps), 사본(dup_copy_set), 사본별 남는 파일, 검사 중 변경, 읽기 오류."""

    groups: list[list[str]] = field(default_factory=list)
    keeps: set[str] = field(default_factory=set)
    copies: set[str] = field(default_factory=set)
    changed: list[Changed] = field(default_factory=list)
    issues: list[ScanIssue] = field(default_factory=list)
    kept_of: dict[str, str] = field(default_factory=dict)  # 사본 경로 → 같은 내용으로 남는 파일 경로
    hashes: dict[str, str] = field(default_factory=dict)   # 해시를 계산한 파일 경로 → SHA-256


def _recent(info: FileInfo) -> float:
    """수정·열람 시각 중 더 최근 값."""
    return max(info.mtime, info.atime)


def _simulated_hash(path: str) -> str:
    """시연용: 해시를 계산하는 도중 파일이 바뀐 상황을 만든다 (1바이트 덧붙이고 수정 시각을 1초 뒤로).

    판정은 fileio.checked가 실제 크기·수정 시각 변화를 보고 한다. 바뀌는 계기만 인위적이다.
    """
    with open(path, "ab") as f:
        f.write(b"\0")
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    return fileio.sha256_file(path)


def find_duplicates(files: FileTable, imp: Callable[[str], float],
                    simulate_change: frozenset[str] = frozenset()) -> DupResult:
    """중복 그룹을 찾고 그룹마다 남길 파일과 사본을 정한다. 크기 0인 파일은 보지 않는다.

    simulate_change에 든 경로는 해시 계산 중 바뀐 것처럼 만들어 '검사 중 변경'을 시연한다.
    """
    result = DupResult()

    # 1. 크기별로 묶기
    by_size: dict[int, list[FileInfo]] = {}
    for info in files.values():
        if info.size > 0:
            by_size.setdefault(info.size, []).append(info)

    # 2. 크기가 같은 파일이 둘 이상일 때만 내용 해시를 비교
    for size in sorted(by_size):
        same_size = sorted(by_size[size], key=lambda f: f.path)
        if len(same_size) < 2 and same_size[0].path not in simulate_change:
            continue  # 크기가 유일하면 중복일 수 없다 (시연 대상은 매번 검사해 변경을 보여 준다)
        by_hash: dict[str, list[FileInfo]] = {}
        for info in same_size:
            hash_fn = _simulated_hash if info.path in simulate_change else fileio.sha256_file
            try:
                digest = fileio.checked(info.path, hash_fn)
            except fileio.ChangedDuringCheck as error:
                result.changed.append(Changed(info.path, error.what))
                continue
            except OSError as error:
                result.issues.append(ScanIssue(info.path, reason_of(error)))
                continue
            result.hashes[info.path] = digest
            by_hash.setdefault(digest, []).append(info)

        # 3. 해시가 같은 파일들이 중복 그룹
        for group in by_hash.values():
            if len(group) >= 2:
                _decide(group, imp, result)

    result.groups.sort(key=lambda g: g[0])
    return result


def _decide(group: list[FileInfo], imp: Callable[[str], float], result: DupResult) -> None:
    """한 중복 그룹에서 남길 파일을 정한다 (결정 3, 7)."""
    result.groups.append([f.path for f in group])
    for info in group:
        info.is_dup = True
    unprotected = [f for f in group if not f.protected]
    if len(unprotected) < len(group):
        # 보호 파일이 남으므로 보호되지 않은 파일은 모두 사본
        kept = min(f.path for f in group if f.protected)
        for f in unprotected:
            result.copies.add(f.path)
            result.kept_of[f.path] = kept
        return
    keep = min(group, key=lambda f: (-imp(f.path), -_recent(f), f.path))
    result.keeps.add(keep.path)
    for f in group:
        if f is not keep:
            result.copies.add(f.path)
            result.kept_of[f.path] = keep.path
