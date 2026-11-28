"""실험 3: 그리디-최적 격차 (결정 19, 27). 평가 기준이 아니라 보고용 수치다.

2단계 후보 12~16개 문제 1000개(고정 시드)에서 세 전략과 완전탐색을 비교한다.
문제의 절반에는 유사 사진 묶음(대표 1장 + 비대표 1~2장)을 넣어, 비대표 손실 할인과
대표의 순서 조건·손실 보정(결정 26)이 들어간 경우도 함께 잰다.
오차율 = (그리디 손실 − 최적 손실) / 최적 손실. 최적 손실이 0인 사례는 비율 없이 따로 센다.
"""
import csv
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage_greedy.candidates import Candidate  # noqa: E402
from storage_greedy.exhaustive import exhaustive  # noqa: E402
from storage_greedy.select import STRATEGIES, Selection, greedy  # noqa: E402
from storage_greedy.similar import DEFAULT_T  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
RUNS = 1000


def add_similar_group(rng: random.Random, cands: list[Candidate]) -> None:
    """후보 일부를 유사 사진 묶음으로 만든다: 비대표는 중요도 × (d+1)/(T+1), 대표는 할인분을 더하고 잠근다."""
    picked = rng.sample(cands, rng.randint(2, 3))
    rep, members = picked[0], picked[1:]
    discount = 0.0
    for m in members:
        d = rng.randint(0, DEFAULT_T)
        m.loss = m.importance * (d + 1) / (DEFAULT_T + 1)
        discount += m.importance - m.loss
    rep.loss = rep.importance + discount
    rep.requires = frozenset(m.path for m in members)


def make(rng: random.Random, with_group: bool) -> tuple[list[Candidate], int]:
    """후보 12~16개(크기 1~100, 중요도 10~100)와 목표(전체 크기의 10~90%)."""
    n = rng.randint(12, 16)
    cands = []
    for i in range(n):
        importance = round(rng.uniform(10, 100), 2)
        cands.append(Candidate(f"f{i}", rng.randint(1, 100), importance, importance))
    if with_group:
        add_similar_group(rng, cands)
    total = sum(c.size for c in cands)
    return cands, int(total * rng.uniform(0.1, 0.9))


def main() -> None:
    """실험을 실행하고 전략별 요약을 출력한다."""
    rng = random.Random(2026)
    rows = []
    gaps = {name: [] for name in STRATEGIES}
    group_gaps = {name: [] for name in STRATEGIES}  # 유사 묶음이 들어간 실행만
    zero_zero = {name: 0 for name in STRATEGIES}
    zero_pos = {name: [] for name in STRATEGIES}
    for run in range(RUNS):
        cands, need = make(rng, with_group=run % 2 == 1)
        opt = Selection("opt", exhaustive(cands, need, limit=len(cands)), need)
        for name, key in STRATEGIES.items():
            g = Selection(name, greedy(cands, need, key), need)
            if opt.loss > 0:
                gap = (g.loss - opt.loss) / opt.loss
                gaps[name].append(gap)
                if run % 2 == 1:
                    group_gaps[name].append(gap)
                rows.append((run, len(cands), need, name, round(opt.loss, 4), round(g.loss, 4), round(gap, 6)))
            elif g.loss == 0:
                zero_zero[name] += 1
                rows.append((run, len(cands), need, name, 0, 0, "그리디도 최적"))
            else:
                zero_pos[name].append(g.loss)
                rows.append((run, len(cands), need, name, 0, round(g.loss, 4), "정의 안 됨"))
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "greedy_gap.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["실행", "후보 수", "목표", "전략", "최적 손실", "그리디 손실", "오차율"])  # 홀수 실행 = 유사 묶음 포함
        writer.writerows(rows)
    print(f"[전체 {RUNS}회]")
    print(f"{'전략':<12} {'중앙값':>8} {'평균':>8} {'최댓값':>8} {'최적 일치':>8}  최적0(0,0) 최적0(0,+)")
    for name in STRATEGIES:
        g = gaps[name]
        same = sum(1 for x in g if abs(x) < 1e-9) / len(g) if g else 0
        print(f"{name:<12} {statistics.median(g):8.2%} {statistics.mean(g):8.2%} {max(g):8.2%} {same:8.1%}"
              f"  {zero_zero[name]:>8} {len(zero_pos[name]):>9}")
    print(f"[유사 묶음 포함 {RUNS // 2}회]")
    for name in STRATEGIES:
        g = group_gaps[name]
        same = sum(1 for x in g if abs(x) < 1e-9) / len(g) if g else 0
        print(f"{name:<12} {statistics.median(g):8.2%} {statistics.mean(g):8.2%} {max(g):8.2%} {same:8.1%}")


if __name__ == "__main__":
    main()
