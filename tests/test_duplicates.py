"""검사 중 변경 확인과 중복 탐지 테스트."""
import os

from storage_greedy import fileio
from storage_greedy.duplicates import find_duplicates
from storage_greedy.importance import importance
from storage_greedy.scan import scan
from tests.builder import NOW, Spec, build


def run(tmp_path, specs, protect=()):
    build(tmp_path, specs)
    r = scan(str(tmp_path), list(protect))
    imp = lambda p: importance(r.files.get(p), str(tmp_path), NOW).total  # noqa: E731
    return r, find_duplicates(r.files, imp)


def rel(paths, base):
    return {os.path.relpath(p, base) for p in paths}


def test_keep_higher_importance(tmp_path):
    _, d = run(tmp_path, [Spec("Documents/a.txt", b"x" * 100), Spec("Downloads/a.txt", b"x" * 100)])
    assert rel(d.keeps, tmp_path) == {"Documents/a.txt"}
    assert rel(d.copies, tmp_path) == {"Downloads/a.txt"}


def test_tie_keeps_more_recent(tmp_path):
    _, d = run(tmp_path, [Spec("p/a.bin", b"y" * 50, mtime_days=100, atime_days=100),
                          Spec("q/a.bin", b"y" * 50, mtime_days=100, atime_days=99)])
    assert rel(d.keeps, tmp_path) == {"q/a.bin"}


def test_protected_member_means_no_keep(tmp_path):
    _, d = run(tmp_path, [Spec("p/a", b"z" * 9), Spec("q/a", b"z" * 9)], protect=[str(tmp_path / "p")])
    assert d.keeps == set() and rel(d.copies, tmp_path) == {"q/a"}


def test_same_size_different_content_not_dup(tmp_path):
    _, d = run(tmp_path, [Spec("a", b"1" * 10), Spec("b", b"2" * 10)])
    assert d.groups == []


def test_zero_byte_files_ignored(tmp_path):
    _, d = run(tmp_path, [Spec("a", b""), Spec("b", b"")])
    assert d.groups == []


def test_changed_during_hash(tmp_path, monkeypatch):
    real = fileio.sha256_file

    def grow(p):
        if p.endswith("b"):
            with open(p, "ab") as f:
                f.write(b"!")
        return real(p)

    monkeypatch.setattr(fileio, "sha256_file", grow)
    _, d = run(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    assert [(os.path.basename(c.path), "크기" in c.what) for c in d.changed] == [("b", True)]
    assert d.groups == []


def test_copy_knows_which_file_is_kept(tmp_path):
    _, d = run(tmp_path, [Spec("Documents/a.txt", b"x" * 100), Spec("Downloads/a.txt", b"x" * 100),
                          Spec("p/b", b"z" * 9), Spec("q/b", b"z" * 9)], protect=[str(tmp_path / "p")])
    kept = {os.path.relpath(c, tmp_path): os.path.relpath(k, tmp_path) for c, k in d.kept_of.items()}
    assert kept == {"Downloads/a.txt": "Documents/a.txt", "q/b": "p/b"}


def test_hashes_kept(tmp_path):
    _, d = run(tmp_path, [Spec("a", b"q" * 10), Spec("b", b"q" * 10)])
    assert len(set(d.hashes.values())) == 1 and len(d.hashes) == 2


def test_simulated_change_is_detected_for_real(tmp_path):
    build(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    r = scan(str(tmp_path), [])
    d = find_duplicates(r.files, lambda p: 50.0, simulate_change=frozenset({str(tmp_path / "b")}))
    assert [(os.path.basename(c.path), c.what) for c in d.changed] == [("b", "크기, 수정 시각")]
