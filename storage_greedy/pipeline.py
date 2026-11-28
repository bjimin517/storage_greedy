"""스캔부터 추천까지 전체 분석을 한 번에 실행한다. 파일은 절대 지우지 않는다."""
import os
import time
from dataclasses import dataclass, field

from storage_greedy.candidates import Candidate, build_candidates
from storage_greedy.duplicates import Changed, DupResult, find_duplicates
from storage_greedy.hashtable import FileTable
from storage_greedy.importance import Importance, importance
from storage_greedy.scan import ScanIssue, scan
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


def analyze(root: str, target: int, protect: list[str], mode: str = "auto",
            T: int = DEFAULT_T, now: float | None = None) -> Analysis:
    """root를 분석해 목표 용량 target을 확보하는 삭제 추천을 만든다."""
    if not os.path.isdir(root):
        raise ValueError(f"폴더가 아닙니다: {root}")
    if mode not in ("auto", "review"):
        raise ValueError(f"유사 사진 모드는 auto 또는 review입니다: {mode}")
    now = time.time() if now is None else now

    scanned = scan(root, protect)
    root_path = scanned.root.path
    imp = {f.path: importance(f, root_path, now) for f in scanned.files.values()}
    dup = find_duplicates(scanned.files, lambda p: imp[p].total)
    unreadable = {i.path for i in dup.issues}
    changed_paths = {c.path for c in dup.changed}
    sim = find_similar(scanned.files, lambda p: imp[p].total, dup.copies | changed_paths | unreadable, T)
    changed = dup.changed + sim.changed
    # 검사 중 바뀐 파일과 읽을 수 없는 파일은 모든 후보에서 뺀다 (결정 24, 28).
    # 이미지로 해석만 안 되는 파일('지문 계산 실패')은 일반 후보로 남는다.
    unreadable |= {i.path for i in sim.failed if i.reason != "지문 계산 실패"}
    excluded = {c.path for c in changed} | unreadable
    stage1, stage2 = build_candidates(scanned.files, imp, dup, sim, mode, T, excluded)
    selections = run_strategies(stage1, stage2, target)

    warnings = []
    if sim.skipped:
        warnings.append("Pillow가 설치되어 있지 않아 유사 사진 탐지를 건너뛰었습니다.")
    for p in scanned.missing_protect:
        warnings.append(f"보호 경로가 존재하지 않습니다: {p}")
    for p in scanned.unmatched_protect:
        warnings.append(f"보호 경로가 스캔 폴더 안에 없습니다: {p}")
    issues = scanned.issues + dup.issues + sim.failed
    if scanned.issues:
        warnings.append("읽지 못한 항목이 있어 폴더 용량이 실제보다 작게 계산됐을 수 있습니다.")

    return Analysis(root_path, scanned.root, scanned.files, imp, dup, sim, stage1, stage2,
                    selections, best(selections), target, mode, T, issues, changed, warnings)
