"""삭제 후보와 삭제 손실 (SPEC 3.6, 결정 8·25·26).

중요도 = 파일 자체의 가치, 삭제 손실 = 지웠을 때 실제로 잃는 가치. 2단계 선택과 평가는 삭제 손실을 쓴다.
"""
from dataclasses import dataclass, field

from storage_greedy.duplicates import DupResult
from storage_greedy.hashtable import FileTable
from storage_greedy.importance import Importance
from storage_greedy.similar import SimilarResult


@dataclass
class Candidate:
    """삭제 후보 하나. requires에 있는 후보가 모두 선택되기 전에는 고를 수 없다(유사 사진 대표).
    kept는 중복 사본일 때 같은 내용으로 남는 파일 경로다."""

    path: str
    size: int
    importance: float
    loss: float
    reasons: list[str] = field(default_factory=list)
    requires: frozenset[str] = frozenset()
    kept: str | None = None


def _labels(imp: Importance) -> list[str]:
    """중요도 점수로 붙는 추천 이유 (결정 15)."""
    labels = []
    if imp.r <= 20:
        labels.append("오래됨")
    if imp.t <= 20:
        labels.append("낮은 중요도 유형")
    return labels


def build_candidates(files: FileTable, imp: dict[str, Importance], dup: DupResult,
                     sim: SimilarResult | None, mode: str, T: int,
                     excluded: set[str]) -> tuple[list[Candidate], list[Candidate]]:
    """(1단계 후보, 2단계 후보)를 만든다. 보호·검사 중 변경·크기 0 파일은 어디에도 넣지 않는다."""
    eligible = {f.path: f for f in files.values()
                if not f.protected and f.path not in excluded and f.size > 0}

    # 1단계: 중복 사본. 원래 중요도 오름차순 → 최근 시각이 오래된 순 → 경로순 (결정 8, 20)
    stage1 = []
    for path in dup.copies:
        if path in eligible:
            info = eligible[path]
            stage1.append(Candidate(path, info.size, imp[path].total, 0.0,
                                    ["중복 사본"] + _labels(imp[path]), kept=dup.kept_of.get(path)))
    stage1.sort(key=lambda c: (c.importance, max(eligible[c.path].mtime, eligible[c.path].atime), c.path))

    # 2단계: 나머지 전부 (dup_keeps 포함). 기본 손실 = 중요도
    stage2 = {}
    for path, info in eligible.items():
        if path in dup.copies:
            continue
        reasons = ["마지막 남은 사본"] if path in dup.keeps else []
        stage2[path] = Candidate(path, info.size, imp[path].total, imp[path].total,
                                 reasons + _labels(imp[path]))

    # auto 모드: 유사 사진 비대표는 할인, 대표는 비대표를 모두 고른 뒤에만 + 할인분을 되돌림 (결정 26)
    if mode == "auto" and sim is not None:
        for group in sim.groups:
            discount_total = 0.0
            member_paths = []
            for member, d in group.members:
                if member not in stage2:
                    continue
                cand = stage2[member]
                cand.loss = cand.importance * (d + 1) / (T + 1)
                cand.reasons.insert(0, "유사 사진")
                discount_total += cand.importance - cand.loss
                member_paths.append(member)
            rep = stage2.get(group.rep)
            if rep is not None and member_paths:
                rep.loss = rep.importance + discount_total
                rep.requires = frozenset(member_paths)
                rep.reasons.insert(0, "유사 사진 묶음의 대표")

    return stage1, sorted(stage2.values(), key=lambda c: c.path)
