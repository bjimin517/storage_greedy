"""조합 선택: 1단계(중복 사본 먼저) + 2단계(그리디 3전략), 결정 27의 엄격한 우선순위 평가 (SPEC 3.7, 3.8)."""
import functools
import math
from dataclasses import dataclass
from typing import Callable

from storage_greedy.candidates import Candidate


@dataclass
class Selection:
    """한 전략의 선택 결과. target은 목표 확보 용량(바이트)."""

    name: str
    chosen: list[Candidate]
    target: int

    @property
    def secured(self) -> int:
        """예상 확보 용량 (논리 크기 합)."""
        return sum(c.size for c in self.chosen)

    @property
    def loss(self) -> float:
        """삭제 손실 합."""
        return sum(c.loss for c in self.chosen)

    @property
    def reached(self) -> bool:
        """목표 용량을 확보했는지."""
        return self.secured >= self.target

    @property
    def excess(self) -> int:
        """목표를 넘겨 확보한 양 (미달이면 0)."""
        return self.secured - self.target if self.reached else 0

    @property
    def count(self) -> int:
        """삭제할 파일 수."""
        return len(self.chosen)


# 2단계 그리디 전략: 정렬 기준 (마지막은 경로순으로 결과를 고정)
STRATEGIES: dict[str, Callable[[Candidate], tuple]] = {
    "손실 낮은 순": lambda c: (c.loss, c.path),
    "큰 파일 순": lambda c: (-c.size, c.path),
    "손실/크기 낮은 순": lambda c: (c.loss / c.size, c.path),
}


def select_stage1(stage1: list[Candidate], target: int) -> list[Candidate]:
    """1단계: 정해진 순서대로 중복 사본을 고르다가 목표에 닿으면 멈춘다."""
    chosen, secured = [], 0
    for c in stage1:
        if secured >= target:
            break
        chosen.append(c)
        secured += c.size
    return chosen


def greedy(stage2: list[Candidate], need: int, key: Callable[[Candidate], tuple]) -> list[Candidate]:
    """2단계 그리디: key 순서로 훑으며 고른다. 잠긴 후보(requires 미충족)는 건너뛰고,
    한 바퀴 뒤에도 부족하면 그사이 풀린 후보를 위해 다시 훑는다."""
    if need <= 0:
        return []
    order = sorted(stage2, key=key)
    chosen: list[Candidate] = []
    chosen_paths: set[str] = set()
    secured = 0
    while True:
        progress = False
        for c in order:
            if secured >= need:
                return chosen
            if c.path in chosen_paths or not c.requires <= chosen_paths:
                continue
            chosen.append(c)
            chosen_paths.add(c.path)
            secured += c.size
            progress = True
        if secured >= need or not progress:
            return chosen


def run_strategies(stage1: list[Candidate], stage2: list[Candidate], target: int) -> list[Selection]:
    """세 전략을 모두 실행한다. 1단계 선택은 공통이고, 부족분이 있을 때만 2단계를 한다."""
    first = select_stage1(stage1, target)
    need = target - sum(c.size for c in first)
    return [Selection(name, first + greedy(stage2, need, key), target) for name, key in STRATEGIES.items()]


def _same(a: float, b: float) -> bool:
    """부동소수점 오차만 같은 값으로 본다 (결정 27)."""
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def compare(a: Selection, b: Selection) -> int:
    """a가 더 좋으면 음수. 목표 확보 → 손실 합 작음 → 초과량 적음 → 파일 수 적음 (결정 27)."""
    if a.reached != b.reached:
        return -1 if a.reached else 1
    if not _same(a.loss, b.loss):
        return -1 if a.loss < b.loss else 1
    if a.excess != b.excess:
        return -1 if a.excess < b.excess else 1
    return (a.count > b.count) - (a.count < b.count)


def best(selections: list[Selection]) -> Selection:
    """가장 좋은 선택. 완전히 같으면 목록에서 앞선 것."""
    return min(selections, key=functools.cmp_to_key(compare))
