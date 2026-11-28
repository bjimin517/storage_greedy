"""스캔부터 추천까지 전체 분석. 파일은 절대 지우지 않는다.

prepare(): 스캔·중요도·중복·유사·후보까지 (목표 용량과 무관, 한 번만).
analyze(): prepare 결과에 목표 용량으로 선택·평가를 더한다.
"""
import os
import time
from dataclasses import dataclass, field

from storage_greedy.candidates import Candidate, build_candidates
from storage_greedy.duplicates import Changed, DupResult, find_duplicates
from storage_greedy.hashtable import FileTable
from storage_greedy.importance import Importance, importance
from storage_greedy.scan import ExcludedEntry, ScanIssue, scan
from storage_greedy.select import Selection, best, run_strategies
from storage_greedy.similar import DEFAULT_T, SimilarResult, find_similar
from storage_greedy.tree import Node


@dataclass
class Analysis:
    """분석 결과 전체 (출력 모듈이 이것만 보고 화면·JSON·HTML을 만든다)."""

    root: str
    tree: Node
    files: FileTable
    imp: dict[str, Importance]
    dup: DupResult
    sim: SimilarResult | None
    stage1: list[Candidate]
    stage2: list[Candidate]
    selections: list[Selection]
    best: Selection
    target: int
    mode: str
    T: int
    issues: list[ScanIssue] = field(default_factory=list)
    changed: list[Changed] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Prepared:
    """목표 용량과 무관한 분석 결과 (용량을 바꿀 때마다 다시 계산하지 않도록 따로 둔다)."""

    root: str
    tree: Node
    files: FileTable
    imp: dict[str, Importance]
    dup: DupResult
    sim: SimilarResult
    stage1: list[Candidate]
    stage2: list[Candidate]
    mode: str
    T: int
    protect: list[str]
    issues: list[ScanIssue] = field(default_factory=list)
    changed: list[Changed] = field(default_factory=list)
    unreadable: set[str] = field(default_factory=set)
    excluded: list[ExcludedEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    simulated: set[str] = field(default_factory=set)


def prepare(root: str, protect: list[str], mode: str = "auto", T: int = DEFAULT_T,
            now: float | None = None, simulate_change: tuple[str, ...] = ()) -> Prepared:
    """스캔부터 삭제 후보까지 만든다. simulate_change는 '검사 중 변경' 시연용 경로들."""
    if not os.path.isdir(root):
        raise ValueError(f"폴더가 아닙니다: {root}")
    if mode not in ("auto", "review"):
        raise ValueError(f"유사 사진 모드는 auto 또는 review입니다: {mode}")
    now = time.time() if now is None else now
    simulated = {os.path.realpath(p) for p in simulate_change}

    scanned = scan(root, protect)
    root_path = scanned.root.path
    imp = {f.path: importance(f, root_path, now) for f in scanned.files.values()}
    dup = find_duplicates(scanned.files, lambda p: imp[p].total, frozenset(simulated))
    unreadable = {i.path for i in dup.issues}
    changed_paths = {c.path for c in dup.changed}
    sim = find_similar(scanned.files, lambda p: imp[p].total, dup.copies | changed_paths | unreadable, T)
    changed = dup.changed + sim.changed
    # 검사 중 바뀐 파일과 읽을 수 없는 파일은 모든 후보에서 뺀다 (결정 24, 28).
    # 이미지로 해석만 안 되는 파일('지문 계산 실패')은 일반 후보로 남는다.
    unreadable |= {i.path for i in sim.failed if i.reason != "지문 계산 실패"}
    excluded = {c.path for c in changed} | unreadable
    stage1, stage2 = build_candidates(scanned.files, imp, dup, sim, mode, T, excluded)

    warnings = []
    if sim.skipped:
        warnings.append("Pillow가 설치되어 있지 않아 유사 사진 탐지를 건너뛰었습니다.")
    for p in scanned.missing_protect:
        warnings.append(f"보호 경로가 존재하지 않습니다: {p}")
    for p in scanned.unmatched_protect:
        warnings.append(f"보호 경로가 스캔 폴더 안에 없습니다: {p}")
    if scanned.issues:
        warnings.append("읽지 못한 항목이 있어 폴더 용량이 실제보다 작게 계산됐을 수 있습니다.")

    return Prepared(root_path, scanned.root, scanned.files, imp, dup, sim, stage1, stage2, mode, T,
                    list(protect), scanned.issues + dup.issues + sim.failed, changed, unreadable,
                    scanned.excluded, warnings, simulated & {c.path for c in changed})


def analyze(root: str, target: int, protect: list[str], mode: str = "auto",
            T: int = DEFAULT_T, now: float | None = None) -> Analysis:
    """root를 분석해 목표 용량 target을 확보하는 삭제 추천을 만든다."""
    p = prepare(root, protect, mode, T, now)
    selections = run_strategies(p.stage1, p.stage2, target)
    return Analysis(p.root, p.tree, p.files, p.imp, p.dup, p.sim, p.stage1, p.stage2,
                    selections, best(selections), target, mode, T, p.issues, p.changed, p.warnings)
