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


def test_unreadable_file_not_recommended(tmp_path):
    import pytest
    if os.geteuid() == 0:
        pytest.skip("root는 권한 검사를 통과함")
    build(tmp_path, [Spec("lockA.dat", size=100), Spec("lockB.dat", size=100), Spec("ok.tmp", size=50)])
    os.chmod(tmp_path / "lockA.dat", 0)
    try:
        a = analyze(str(tmp_path), 10**6, [], now=NOW)
    finally:
        os.chmod(tmp_path / "lockA.dat", 0o644)
    assert all(not c.path.endswith("lockA.dat") for s in a.selections for c in s.chosen)
    assert [(os.path.basename(i.path), i.reason) for i in a.issues] == [("lockA.dat", "권한 없음")]


def test_unreadable_photo_reported_as_permission(tmp_path):
    import pytest
    if os.geteuid() == 0:
        pytest.skip("root는 권한 검사를 통과함")
    build(tmp_path, [Spec("p.jpg", size=100)])
    os.chmod(tmp_path / "p.jpg", 0)
    try:
        a = analyze(str(tmp_path), 10, [], now=NOW)
    finally:
        os.chmod(tmp_path / "p.jpg", 0o644)
    assert [(os.path.basename(i.path), i.reason) for i in a.issues] == [("p.jpg", "권한 없음")]
    assert a.best.chosen == []
