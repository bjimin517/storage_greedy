"""삭제 후보와 삭제 손실 테스트."""
import math
import os

from storage_greedy.candidates import build_candidates
from storage_greedy.duplicates import DupResult
from storage_greedy.hashtable import FileInfo, FileTable
from storage_greedy.importance import Importance
from storage_greedy.similar import SimilarGroup, SimilarResult


def mk(entries):  # (경로, 크기, 중요도, 최근 시각, 보호)
    ft, imp = FileTable(), {}
    for p, size, total, recent, prot in entries:
        ft.add(FileInfo(p, size, os.path.splitext(p)[1], recent, recent, prot))
        imp[p] = Importance(total, 50, 50, 50)
    return ft, imp


def dup(keeps=(), copies=()):
    return DupResult([], set(keeps), set(copies), [], [])


def test_stage1_order_and_zero_loss():
    ft, imp = mk([("c1", 5, 30, 100, False), ("c2", 5, 30, 200, False), ("c3", 5, 20, 300, False)])
    s1, _ = build_candidates(ft, imp, dup(copies={"c1", "c2", "c3"}), None, "auto", 10, set())
    assert [c.path for c in s1] == ["c3", "c1", "c2"]
    assert all(c.loss == 0 and "중복 사본" in c.reasons for c in s1)


def test_keep_goes_to_stage2_with_label():
    ft, imp = mk([("k", 5, 70, 0, False), ("c", 5, 30, 0, False)])
    _, s2 = build_candidates(ft, imp, dup(keeps={"k"}, copies={"c"}), None, "auto", 10, set())
    assert [(c.path, c.loss) for c in s2] == [("k", 70)]
    assert "마지막 남은 사본" in s2[0].reasons


def sim_case(mode):
    ft, imp = mk([("M.jpg", 9, 80, 0, False), ("R.jpg", 9, 90, 0, False)])
    sim = SimilarResult([SimilarGroup("R.jpg", [("M.jpg", 0)])], [], [], False)
    _, s2 = build_candidates(ft, imp, dup(), sim, mode, 10, set())
    return {c.path: c for c in s2}


def test_similar_losses_auto():
    cand, m_loss = sim_case("auto"), 80 * 1 / 11
    assert math.isclose(cand["M.jpg"].loss, m_loss)
    assert math.isclose(cand["R.jpg"].loss, 90 + (80 - m_loss))
    assert cand["R.jpg"].requires == frozenset({"M.jpg"})


def test_review_mode_no_discount():
    cand = sim_case("review")
    assert (cand["M.jpg"].loss, cand["R.jpg"].loss, cand["R.jpg"].requires) == (80, 90, frozenset())


def test_excluded_protected_zero_size_absent():
    ft, imp = mk([("p", 5, 50, 0, True), ("x", 5, 50, 0, False), ("z", 0, 50, 0, False), ("ok", 5, 50, 0, False)])
    s1, s2 = build_candidates(ft, imp, dup(), None, "auto", 10, {"x"})
    assert [c.path for c in s1 + s2] == ["ok"]


def test_reason_labels():
    ft = FileTable()
    ft.add(FileInfo("a.dmg", 5, ".dmg", 0, 0, False))
    _, s2 = build_candidates(ft, {"a.dmg": Importance(19.0, 20, 10, 30)}, dup(), None, "auto", 10, set())
    assert {"오래됨", "낮은 중요도 유형"} <= set(s2[0].reasons)
