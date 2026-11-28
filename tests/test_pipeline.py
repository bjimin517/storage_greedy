"""전체 분석 파이프라인 테스트."""
import os

from storage_greedy.pipeline import analyze
from tests.builder import NOW, Spec, build


def test_end_to_end(tmp_path):
    build(tmp_path, [Spec("Documents/r.pdf", b"d" * 4000), Spec("Downloads/r.pdf", b"d" * 4000),
                     Spec("Downloads/setup.dmg", size=3000, mtime_days=400),
                     Spec("Documents/keep.docx", size=5000)])
    a = analyze(str(tmp_path), 6000, [], now=NOW)
    assert [os.path.relpath(c.path, tmp_path) for c in a.best.chosen] == \
           ["Downloads/r.pdf", "Downloads/setup.dmg"]
    assert a.best.reached


def test_protected_never_recommended(tmp_path):
    build(tmp_path, [Spec("keep/a.tmp", size=100), Spec("b.tmp", size=10)])
    a = analyze(str(tmp_path), 10**6, [str(tmp_path / "keep")], now=NOW)
    assert all("keep" not in c.path for s in a.selections for c in s.chosen)
