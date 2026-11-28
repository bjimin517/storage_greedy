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
