"""실험 2: 완전탐색 최대 파일 수 정하기 (결정 16). 1회 5초 안에 끝나는 가장 큰 n을 잰다."""
import csv
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage_greedy.candidates import Candidate  # noqa: E402
from storage_greedy.exhaustive import exhaustive  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
BUDGET = 5.0


def make(rng: random.Random, n: int) -> tuple[list[Candidate], int]:
    """고정 시드 후보 n개와 목표(전체 크기의 절반)."""
    cands = [Candidate(f"f{i}", rng.randint(1, 100), rng.uniform(10, 100), 0.0) for i in range(n)]
    for c in cands:
        c.loss = c.importance
    return cands, sum(c.size for c in cands) // 2


def main() -> None:
    """n = 10부터 늘려 가며 시간을 재고, 처음 5초를 넘으면 멈춘다."""
    rng = random.Random(2026)
    rows, best_n = [], None
    n = 10
    while True:
        cands, need = make(rng, n)
        start = time.perf_counter()
        exhaustive(cands, need, limit=n)
        elapsed = time.perf_counter() - start
        rows.append((n, 2**n, round(elapsed, 3)))
        print(f"n={n:2d}  부분집합 {2**n:>9,}개  {elapsed:7.3f}초")
        if elapsed > BUDGET:
            break
        best_n = n
        n += 1
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "exhaustive_time.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["n", "부분집합 수", "초"])
        writer.writerows(rows)
    print(f"5초 이내 최대 n = {best_n}")


if __name__ == "__main__":
    main()
