"""1·2단계 선택과 결정 27 평가 테스트."""
from storage_greedy.select import STRATEGIES, Selection, best, greedy, run_strategies, select_stage1
from tests.builder import cand as C


def test_stage1_stops_at_target():
    assert [c.path for c in select_stage1([C("a", 5, 0), C("b", 5, 0), C("c", 5, 0)], 8)] == ["a", "b"]


def test_stage1_enough_skips_stage2():
    sels = run_strategies([C("a", 10, 0)], [C("x", 1, 1)], 8)
    assert all([c.path for c in s.chosen] == ["a"] for s in sels)


def test_locked_rep_rescan():
    picked = greedy([C("R", 100, 1, requires={"M"}), C("M", 10, 2)], 105, STRATEGIES["큰 파일 순"])
    assert [c.path for c in picked] == ["M", "R"]


def test_unreachable_target():
    sels = run_strategies([], [C("x", 1, 1), C("y", 2, 1)], 100)
    assert all(not s.reached and s.count == 2 for s in sels)


def test_compare_priority():
    a = Selection("a", [C("p", 11, 0.1), C("q", 1, 0.2)], 10)   # 손실 0.3, 초과 2
    b = Selection("b", [C("r", 10, 0.3)], 10)                   # 손실 0.3, 초과 0
    assert best([a, b]).name == "b"                              # 손실이 같으면(부동소수점) 초과량
    c = Selection("c", [C("s", 5, 0.0)], 10)                     # 미달
    assert best([c, a]).name == "a"


def test_file_count_breaks_last_tie():
    a = Selection("a", [C("p", 5, 1), C("q", 5, 1)], 10)
    b = Selection("b", [C("r", 10, 2)], 10)
    assert best([a, b]).name == "b"
