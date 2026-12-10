"""단순 규칙 비교 실험(experiments/exp_simple_rule.py)의 문제 생성, 오래된 순 규칙, 집계 테스트."""
import random

import pytest

from tests.builder import Spec, build


def _row(**changes):
    """집계 테스트용 결과 한 줄 (실행 하나 = 한 줄)."""
    row = {"상황": "가", "실행": 0, "부족분": 10, "오래된 순 손실": 15.0, "큰 파일 순 손실": 13.0,
           "추천 손실": 11.0, "최적 손실": 10.0, "오래된 순 초": 0.1, "추천 초": 0.2, "완전탐색 초": 0.3}
    return {**row, **changes}


def test_problems_are_same_as_scenario_experiment():
    # 같은 시드면 네 상황 실험과 같은 순서로 같은 폴더·목표 비율을 만든다 (결과를 맞대어 볼 수 있도록)
    from experiments.exp_scenarios import SCENARIOS
    from experiments.exp_simple_rule import problems
    rng = random.Random(5)
    expected = []
    for name, make in SCENARIOS.items():
        for run in range(2):
            expected.append((name, run, make(rng), rng.uniform(0.1, 0.9)))
    assert list(problems(random.Random(5), runs=2)) == expected


def test_oldest_first_uses_more_recent_of_modified_and_accessed(tmp_path, now):
    # 크기를 달리해 중복 검사(내용 읽기)를 피한다. b는 수정은 오래됐지만 최근에 열어 봤으므로 a보다 뒤에 온다
    from experiments.exp_simple_rule import oldest_first
    from storage_greedy.pipeline import prepare
    build(tmp_path, [
        Spec("Downloads/a.zip", size=100, mtime_days=200.5),
        Spec("Downloads/b.zip", size=110, mtime_days=400.5, atime_days=3.5),
        Spec("Downloads/c.zip", size=120, mtime_days=50.5),
    ], now=now)
    p = prepare(str(tmp_path), [], now=now)
    chosen = oldest_first(p, 150)
    assert [c.path.rsplit("/", 1)[1] for c in chosen] == ["a.zip", "c.zip"]


def test_run_case_compares_rule_with_recommendation_and_optimum(tmp_path, now):
    # 사본 1개(100B)를 1단계에서 고르면 부족분은 300B.
    # 오래된 순은 가장 오래된 c.docx(400B, 중요한 문서)를 고르고, 최적·추천은 b.dmg(300B) 하나다.
    from experiments.exp_simple_rule import run_case
    build(tmp_path, [
        Spec("Documents/a.pdf", content=b"x" * 100, mtime_days=1.5),
        Spec("Downloads/a.pdf", content=b"x" * 100, mtime_days=1.5),
        Spec("Downloads/b.dmg", size=300, mtime_days=200.5),
        Spec("Documents/c.docx", size=400, mtime_days=400.5),
    ], now=now)
    row = run_case(str(tmp_path), 400 / 900)
    assert row["부족분"] == 300
    assert row["최적 손실"] == pytest.approx(22.0)
    assert row["추천 손실"] == pytest.approx(22.0)
    assert row["오래된 순 손실"] == pytest.approx(73.0)
    assert row["큰 파일 순 손실"] == pytest.approx(73.0)


def test_summary_counts_wins_and_skips_zero_optimum_in_gap():
    from experiments.exp_simple_rule import summarize
    rows = [
        _row(실행=0),                                                  # 추천이 더 좋음
        _row(실행=1, **{"오래된 순 손실": 11.0}),                         # 같음
        _row(실행=2, **{"오래된 순 손실": 10.0}),                         # 오래된 순이 더 좋음
        _row(실행=3, **{"오래된 순 손실": 0.0, "추천 손실": 0.0, "최적 손실": 0.0}),  # 1단계만으로 달성
    ]
    s = summarize(rows)["가"]
    assert s["횟수"] == 4
    assert s["최적 손실 0"] == 1
    assert (s["추천이 나음"], s["같음"], s["오래된 순이 나음"]) == (1, 2, 1)
    assert s["오래된 순"]["오차율 중앙값"] == pytest.approx(0.1)  # 50%, 10%, 0% 의 중앙값
    assert s["추천"]["오차율 중앙값"] == pytest.approx(0.1)


def test_summary_has_overall_group():
    from experiments.exp_simple_rule import summarize
    rows = [_row(), _row(상황="나")]
    s = summarize(rows)
    assert list(s) == ["가", "나", "전체"]
    assert s["전체"]["횟수"] == 2
