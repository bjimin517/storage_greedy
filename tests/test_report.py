"""터미널·JSON 출력 테스트."""
import json

from storage_greedy.pipeline import analyze
from storage_greedy.report import render_text, to_json_dict
from tests.builder import NOW, Spec, build


def test_text_and_json(tmp_path):
    build(tmp_path, [Spec("a.tmp", size=2048)])
    a = analyze(str(tmp_path), 1024, [], now=NOW)
    text = render_text(a, depth=3)
    assert all(s in text for s in ("예상 확보 용량", "추천 삭제 목록", "전략 비교"))
    assert "목표 확보 불가" in render_text(analyze(str(tmp_path), 10**9, [], now=NOW), depth=3)
    d = json.loads(json.dumps(to_json_dict(a)))
    assert {"target", "tree", "recommendation", "strategies", "issues",
            "changed", "similar_review", "note"} <= d.keys()
    assert d["target"] == 1024 and d["tree"][0]["parent"] is None


def test_table_aligns_korean_display_width():
    from storage_greedy.report import _display_width, _table
    lines = _table(["경로", "x"], [["가나다", "1"], ["abc", "2"]])
    assert len({_display_width(line.split("|")[0]) for line in lines if "|" in line}) == 1
    assert _display_width("가a") == 3


def test_duplicate_row_shows_kept_file(tmp_path):
    build(tmp_path, [Spec("Documents/r.pdf", b"d" * 4000), Spec("Downloads/r.pdf", b"d" * 4000)])
    a = analyze(str(tmp_path), 1000, [], now=NOW)
    assert "중복 사본 (남는 파일: Documents/r.pdf)" in render_text(a, depth=1)
    assert to_json_dict(a)["recommendation"]["items"][0]["kept"].endswith("Documents/r.pdf")
