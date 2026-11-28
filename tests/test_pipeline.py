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


def _gradient(path, w=64, h=64):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("L", (w, h))
    img.putdata([x * 4 for y in range(h) for x in range(w)])
    img.save(path)


def test_photo_changed_during_fingerprint_is_excluded(tmp_path, monkeypatch):
    from storage_greedy import similar
    _gradient(tmp_path / "a.png")
    real = similar._fingerprint

    def touch_then_read(path):
        with open(path, "ab") as f:
            f.write(b"\0")
        return real(path)

    monkeypatch.setattr(similar, "_fingerprint", touch_then_read)
    a = analyze(str(tmp_path), 10**9, [], now=NOW)
    assert [os.path.basename(c.path) for c in a.changed] == ["a.png"]
    assert all(not c.path.endswith("a.png") for s in a.selections for c in s.chosen)


def test_dup_keep_photo_can_be_similar_rep(tmp_path):
    import shutil
    _gradient(tmp_path / "Pictures" / "big.png", 128, 128)
    (tmp_path / "Downloads").mkdir()
    shutil.copyfile(tmp_path / "Pictures" / "big.png", tmp_path / "Downloads" / "big.png")
    _gradient(tmp_path / "small.png", 32, 32)
    a = analyze(str(tmp_path), 10**9, [], now=NOW)
    assert [os.path.relpath(c.path, tmp_path) for c in a.stage1] == ["Downloads/big.png"]
    rep = next(c for c in a.stage2 if c.path.endswith("Pictures/big.png"))
    assert {os.path.basename(p) for p in rep.requires} == {"small.png"}
    assert {"유사 사진 묶음의 대표", "마지막 남은 사본"} <= set(rep.reasons)


def test_prepare_reused_for_two_targets(tmp_path):
    from storage_greedy.pipeline import prepare
    from storage_greedy.select import run_strategies
    build(tmp_path, [Spec("a.tmp", size=3000), Spec("b.tmp", size=1000)])
    p = prepare(str(tmp_path), [], now=NOW)
    assert [run_strategies(p.stage1, p.stage2, t)[0].count for t in (500, 3500)] == [1, 2]
    assert analyze(str(tmp_path), 3500, [], now=NOW).best.count == 2


def test_prepare_marks_simulated(tmp_path):
    from storage_greedy.pipeline import prepare
    build(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    p = prepare(str(tmp_path), [], now=NOW, simulate_change=(str(tmp_path / "b"),))
    assert p.simulated == {os.path.realpath(tmp_path / "b")} and len(p.changed) == 1
