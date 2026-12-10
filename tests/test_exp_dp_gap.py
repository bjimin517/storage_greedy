"""후보가 많을 때의 그리디-최적 비교 실험(experiments/exp_dp_gap.py) 테스트.

핵심은 DP가 구한 최적 손실이 완전탐색과 같은지다. 그래야 완전탐색이 못 도는 후보 1,000개에서도 믿을 수 있다.
"""
import math
import random

import pytest

from storage_greedy.candidates import Candidate
from storage_greedy.exhaustive import exhaustive
from storage_greedy.select import Selection

KB = 1024


def _cands(sizes_kb, losses):
    """KB 단위 크기와 손실로 후보 목록을 만든다."""
    return [Candidate(f"f{i}", s * KB, l, l) for i, (s, l) in enumerate(zip(sizes_kb, losses))]


def test_dp_matches_exhaustive_on_random_small_problems():
    from experiments.exp_dp_gap import dp_min_loss
    rng = random.Random(11)
    for _ in range(300):
        n = rng.randint(1, 12)
        cands = _cands([rng.randint(1, 40) for _ in range(n)], [round(rng.uniform(10, 100), 2) for _ in range(n)])
        total = sum(c.size for c in cands)
        need = rng.randint(1, total)  # KB의 배수가 아닌 목표도 섞인다
        opt = Selection("opt", exhaustive(cands, need, limit=n), need).loss
        assert math.isclose(dp_min_loss(cands, need), opt, abs_tol=1e-9)


def test_dp_loss_is_zero_when_nothing_is_needed():
    from experiments.exp_dp_gap import dp_min_loss
    assert dp_min_loss(_cands([3, 5], [10.0, 20.0]), 0) == 0


def test_dp_takes_everything_when_need_is_total():
    from experiments.exp_dp_gap import dp_min_loss
    assert math.isclose(dp_min_loss(_cands([3, 5], [10.5, 20.25]), 8 * KB), 30.75)


def test_dp_is_infinite_when_target_cannot_be_reached():
    from experiments.exp_dp_gap import dp_min_loss
    assert dp_min_loss(_cands([3, 5], [10.0, 20.0]), 8 * KB + 1) == math.inf


def test_dp_picks_small_cheap_files_over_one_big_costly_file():
    from experiments.exp_dp_gap import dp_min_loss
    # 10KB 확보: 큰 파일 하나(손실 90)보다 작은 파일 둘(손실 30 + 30)이 낫다
    assert math.isclose(dp_min_loss(_cands([10, 5, 5], [90.0, 30.0, 30.0]), 10 * KB), 60.0)


def test_dp_rejects_size_that_is_not_a_kb_multiple():
    from experiments.exp_dp_gap import dp_min_loss
    with pytest.raises(ValueError):
        dp_min_loss([Candidate("a", 1500, 10.0, 10.0)], 100)


@pytest.mark.parametrize("n", [50, 1000])
def test_make_builds_kb_sized_problem(n):
    from experiments.exp_dp_gap import make
    cands, need = make(random.Random(3), n)
    assert len(cands) == n
    assert all(c.size % KB == 0 and KB <= c.size <= 1024 * KB for c in cands)
    assert all(10 <= c.importance <= 100 and c.loss == c.importance for c in cands)
    total = sum(c.size for c in cands)
    assert 0.1 * total <= need <= 0.9 * total


def test_make_is_same_for_same_seed():
    from experiments.exp_dp_gap import make
    assert make(random.Random(5), 50) == make(random.Random(5), 50)


def test_run_case_reports_three_strategies_and_best_of_three():
    from experiments.exp_dp_gap import BEST, make, run_case
    cands, need = make(random.Random(8), 50)
    rows = run_case(cands, need)
    assert [r["전략"] for r in rows] == ["손실 낮은 순", "큰 파일 순", "손실/크기 낮은 순", BEST]
    opt = rows[0]["최적 손실"]
    assert all(r["최적 손실"] == opt and r["손실"] >= opt - 1e-9 for r in rows)
    assert rows[3]["손실"] == min(r["손실"] for r in rows[:3])


def test_summarize_counts_median_max_and_matches():
    from experiments.exp_dp_gap import summarize
    rows = [{"후보 수": 50, "전략": "가", "최적 손실": 10.0, "손실": x} for x in (10.0, 11.0, 13.0)]
    s = summarize(rows)[50]["가"]
    assert s["문제 수"] == 3
    assert math.isclose(s["중앙값"], 0.1)
    assert math.isclose(s["최댓값"], 0.3)
    assert s["최적과 같음"] == 1
