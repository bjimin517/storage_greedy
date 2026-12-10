"""네 상황 실험(experiments/exp_scenarios.py)의 폴더 생성, 비교 조건, 집계 규칙 테스트."""
import random

import pytest

from storage_greedy.importance import type_score
from tests.builder import Spec, build

NAMES = ["중요한 대용량 파일", "저중요도 소형 파일", "중복 사본이 많은 폴더", "여러 종류가 섞인 폴더"]


def _ext(spec):
    """파일 경로의 확장자."""
    return "." + spec.rel.rsplit(".", 1)[1]


def _row(**changes):
    """집계 테스트용 결과 한 줄."""
    row = {"상황": "가", "실행": 0, "전략": "손실 낮은 순", "부족분": 10, "손실": 12.0, "최적 손실": 10.0,
           "파일 수": 3, "초과": 5, "추천": "손실 낮은 순", "그리디 초": 0.1, "완전탐색 초": 0.2}
    return {**row, **changes}


@pytest.mark.parametrize("name", NAMES)
def test_same_seed_makes_same_folder(name):
    from experiments.exp_scenarios import SCENARIOS
    assert SCENARIOS[name](random.Random(7)) == SCENARIOS[name](random.Random(7))


@pytest.mark.parametrize("name", NAMES)
def test_stage2_candidate_count_is_12_to_16(name, tmp_path, now):
    from experiments.exp_scenarios import SCENARIOS
    from storage_greedy.pipeline import prepare
    for seed in range(5):
        root = tmp_path / str(seed)
        build(root, SCENARIOS[name](random.Random(seed)))
        assert 12 <= len(prepare(str(root), [], now=now).stage2) <= 16


def test_important_large_files_are_bigger_and_more_important():
    from experiments.exp_scenarios import SCENARIOS
    for seed in range(20):
        specs = SCENARIOS["중요한 대용량 파일"](random.Random(seed))
        large = [s for s in specs if s.rel.startswith("Documents/")]
        rest = [s for s in specs if not s.rel.startswith("Documents/")]
        assert min(s.size for s in large) >= max(s.size for s in rest)
        assert min(type_score(_ext(s)) for s in large) > max(type_score(_ext(s)) for s in rest)


def test_low_importance_files_are_small():
    from experiments.exp_scenarios import SCENARIOS
    for seed in range(20):
        specs = SCENARIOS["저중요도 소형 파일"](random.Random(seed))
        low = [s for s in specs if type_score(_ext(s)) == 10]
        rest = [s for s in specs if type_score(_ext(s)) > 10]
        assert 9 <= len(low) <= 12 and 3 <= len(rest) <= 4
        assert max(s.size for s in low) < min(s.size for s in rest)


def test_duplicate_folder_has_one_to_three_copies_per_group(tmp_path, now):
    from experiments.exp_scenarios import SCENARIOS
    from storage_greedy.pipeline import prepare
    build(tmp_path, SCENARIOS["중복 사본이 많은 폴더"](random.Random(3)))
    p = prepare(str(tmp_path), [], now=now)
    assert 4 <= len(p.dup.keeps) <= 6
    copies = [sum(kept == keep for kept in p.dup.kept_of.values()) for keep in p.dup.keeps]
    assert all(1 <= c <= 3 for c in copies)


def test_nonempty_work_folder_is_rejected(tmp_path):
    from experiments.exp_scenarios import check_work_folder
    (tmp_path / "내파일.txt").write_text("보존")
    with pytest.raises(ValueError):
        check_work_folder(str(tmp_path))
    assert (tmp_path / "내파일.txt").read_text() == "보존"


def test_run_case_compares_strategies_with_optimum_of_same_shortage(tmp_path):
    # 사본 1개(100B)를 1단계에서 고르면 부족분은 300B. 최적은 b(300B) 하나다.
    from experiments.exp_scenarios import run_case
    build(tmp_path, [
        Spec("Documents/a.pdf", content=b"x" * 100, mtime_days=1.5),
        Spec("Downloads/a.pdf", content=b"x" * 100, mtime_days=1.5),
        Spec("Downloads/b.dmg", size=300, mtime_days=400.5),
        Spec("Documents/c.docx", size=400, mtime_days=1.5),
    ])
    rows = run_case(str(tmp_path), 400 / 900)
    assert [r["전략"] for r in rows] == ["손실 낮은 순", "큰 파일 순", "손실/크기 낮은 순"]
    assert {r["부족분"] for r in rows} == {300}
    assert {r["최적 손실"] for r in rows} == {19.0}
    assert [r["손실"] for r in rows] == [19.0, 100.0, 19.0]


def test_summary_excludes_zero_optimum_from_gap_and_counts_it():
    from experiments.exp_scenarios import summarize
    rows = [_row(실행=0), _row(실행=1, 부족분=-5, 손실=0.0, **{"최적 손실": 0.0})]
    s = summarize(rows)["가"]
    assert s["횟수"] == 2
    assert s["최적 손실 0"] == 1
    assert s["1단계만으로 달성"] == 1
    assert s["전략"]["손실 낮은 순"]["오차율 중앙값"] == pytest.approx(0.2)


def test_summary_of_recommended_result_uses_recommended_strategy_only():
    from experiments.exp_scenarios import summarize
    rows = [_row(추천="큰 파일 순"), _row(전략="큰 파일 순", 손실=10.0, 추천="큰 파일 순")]
    assert summarize(rows)["가"]["추천 결과"]["최적과 같은 비율"] == 1.0
