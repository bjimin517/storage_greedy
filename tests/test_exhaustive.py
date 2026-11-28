"""비트마스크 완전탐색 테스트."""
import random

import pytest

from storage_greedy.exhaustive import MAX_FILES, exhaustive
from storage_greedy.select import STRATEGIES, Selection, compare, greedy
from tests.builder import cand as C


def test_beats_loss_greedy():
    cands = [C("X", 1, 1), C("Y", 10, 5)]
    assert [c.path for c in greedy(cands, 10, STRATEGIES["손실 낮은 순"])] == ["X", "Y"]  # 손실 6
    assert [c.path for c in exhaustive(cands, 10)] == ["Y"]                              # 손실 5


def test_respects_requires():
    cands = [C("R", 10, 1, requires={"M"}), C("M", 1, 50), C("Z", 10, 30)]
    assert [c.path for c in exhaustive(cands, 10)] == ["Z"]


def test_never_worse_than_greedy_random():
    rng = random.Random(0)
    for _ in range(200):
        cands = [C(f"f{i}", rng.randint(1, 50), rng.randint(10, 100)) for i in range(8)]
        need = rng.randint(1, 200)
        opt = Selection("opt", exhaustive(cands, need), need)
        for key in STRATEGIES.values():
            assert compare(opt, Selection("g", greedy(cands, need, key), need)) <= 0


def test_too_many_files_rejected():
    with pytest.raises(ValueError):
        exhaustive([C(f"f{i}", 1, 1) for i in range(MAX_FILES + 1)], 1)


def test_unreachable_target_picks_all_like_greedy():
    cands = [C("a", 1, 5), C("b", 2, 1), C("c", 3, 9)]
    assert [c.path for c in exhaustive(cands, 100)] == ["a", "b", "c"]
