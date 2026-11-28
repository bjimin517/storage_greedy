"""스택 기반 스캔 테스트 (가짜 폴더에서만)."""
import os

import pytest

from storage_greedy.scan import scan
from tests.builder import Spec, build


def test_scan_sizes_and_exclusions(tmp_path):
    build(tmp_path, [Spec("a.txt", size=10), Spec("sub/b.txt", size=5),
                     Spec(".hidden/x.txt", size=7), Spec(".env", size=3),
                     Spec(".cache/c.tmp", size=4), Spec("Library/l.txt", size=2),
                     Spec(".DS_Store", size=1)])
    r = scan(str(tmp_path), [])
    assert sorted(os.path.relpath(f.path, tmp_path) for f in r.files.values()) == \
           [".cache/c.tmp", "a.txt", "sub/b.txt"]
    assert r.root.size == 19


def test_symlink_not_followed(tmp_path):
    build(tmp_path, [Spec("real/f.txt", size=8)])
    os.symlink(tmp_path / "real", tmp_path / "link")
    assert scan(str(tmp_path), []).root.size == 8


def test_protect_forms(tmp_path, monkeypatch):
    build(tmp_path, [Spec("keep/x.txt", size=1), Spec("keep/y/z.txt", size=1), Spec("other.txt", size=1)])
    monkeypatch.chdir(tmp_path)
    r = scan(str(tmp_path), ["keep/", "nope"])
    prot = sorted(os.path.relpath(f.path, tmp_path) for f in r.files.values() if f.protected)
    assert prot == ["keep/x.txt", "keep/y/z.txt"]
    assert r.missing_protect == ["nope"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root는 권한 검사를 통과함")
def test_permission_issue(tmp_path):
    build(tmp_path, [Spec("ok.txt", size=1), Spec("locked/s.txt", size=1)])
    os.chmod(tmp_path / "locked", 0)
    try:
        r = scan(str(tmp_path), [])
    finally:
        os.chmod(tmp_path / "locked", 0o755)
    assert [(os.path.basename(i.path), i.reason) for i in r.issues] == [("locked", "권한 없음")]


def test_protect_matches_despite_unicode_form(tmp_path):
    import unicodedata
    nfd = unicodedata.normalize("NFD", "가족사진")
    build(tmp_path, [Spec(f"{nfd}/a.mov", size=5), Spec("b.mov", size=5)])
    typed = str(tmp_path / unicodedata.normalize("NFC", "가족사진"))
    if not os.path.exists(typed):
        pytest.skip("이 파일 시스템은 정규화 형식을 구분함")
    r = scan(str(tmp_path), [typed])
    assert [os.path.basename(f.path) for f in r.files.values() if f.protected] == ["a.mov"]


def test_protect_matches_despite_case(tmp_path):
    build(tmp_path, [Spec("Work/b.mov", size=5)])
    typed = str(tmp_path / "work")
    if not os.path.exists(typed):
        pytest.skip("대소문자를 구분하는 파일 시스템")
    r = scan(str(tmp_path), [typed])
    assert all(f.protected for f in r.files.values())


def test_protect_ancestor_of_root_protects_everything(tmp_path):
    build(tmp_path, [Spec("sub/a.txt", size=3)])
    r = scan(str(tmp_path / "sub"), [str(tmp_path)])
    assert all(f.protected for f in r.files.values()) and r.unmatched_protect == []


def test_excluded_entries_recorded(tmp_path):
    build(tmp_path, [Spec("a.txt", size=1), Spec(".hidden/x.txt", size=1), Spec("sub/.DS_Store", size=1)])
    r = scan(str(tmp_path), [])
    got = sorted((os.path.relpath(e.path, tmp_path), os.path.relpath(e.parent, tmp_path), e.is_dir) for e in r.excluded)
    assert got == [(".hidden", ".", True), ("sub/.DS_Store", "sub", False)]
    assert r.root.size == 1   # 크기에는 여전히 넣지 않음
