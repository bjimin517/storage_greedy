"""화면용 explain JSON 테스트."""
import json
import math
from dataclasses import replace

from storage_greedy.explain import explain
from tests.builder import cand


def test_status_and_reasons(demo_prepared):
    e = explain(demo_prepared, 2 * 1024**2)
    by = {f["rel"]: f for f in e["files"]}
    assert by["Downloads/보고서.pdf"]["status"] == "삭제 추천"
    assert by["Downloads/보고서.pdf"]["kept_rel"] == "Documents/보고서.pdf"
    assert by["Documents/중요/계약서.docx"]["status"] == "보호"
    assert by["Downloads/잠김.bin"]["status"] == "읽기 실패"
    assert by["Desktop/작업중.log"]["status"] == "검사 중 변경" and by["Desktop/작업중.log"]["simulated"]
    imp = by["Pictures/사진.png"]["importance"]
    assert math.isclose(imp["wt"] + imp["wr"] + imp["wl"], imp["total"])
    json.dumps(e)


def test_target_zero_deletes_nothing(demo_prepared):
    e = explain(demo_prepared, 0)
    assert all(f["status"] != "삭제 추천" for f in e["files"]) and e["stage1"]["order"] == []


def test_unreachable_target(demo_prepared):
    e = explain(demo_prepared, 10**12)
    assert not next(s for s in e["strategies"] if s["name"] == e["best"])["reached"]


def test_exhaustive_modes(demo_prepared):
    assert explain(demo_prepared, 2 * 1024**2)["exhaustive"]["status"] == "done"     # 후보 ≤ 16
    many = replace(demo_prepared, stage2=demo_prepared.stage2 + [cand(f"x{i}", 1, 1) for i in range(10)])
    assert explain(many, 10**6)["exhaustive"]["status"] == "button"
    assert explain(many, 10**6, run_exhaustive=True)["exhaustive"]["status"] == "done"


def test_tree_includes_excluded(demo_prepared):
    assert any(r.get("excluded") and r["name"] == ".DS_Store" for r in explain(demo_prepared, 0)["tree"])


def test_dup_and_similar_sections(demo_prepared):
    e = explain(demo_prepared, 2 * 1024**2)
    assert any(g["kept_rel"] == "Documents/보고서.pdf" for g in e["dup"]["groups"])
    g = e["similar"]["groups"][0]
    assert g["rep_rel"] == "Pictures/사진.png" and len(g["bits"]["Pictures/사진.png"]) == 64
