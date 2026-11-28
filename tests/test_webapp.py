"""브라우저용 진입점 테스트."""
import json
import os

import pytest

from storage_greedy import webapp
from tests.builder import NOW


@pytest.fixture(autouse=True)
def restore_lock(tmp_path):
    yield
    locked = tmp_path / "demo" / "Downloads" / "잠김.bin"
    if locked.exists():
        os.chmod(locked, 0o644)


def test_demo_flow_and_protect_toggle(tmp_path):
    assert json.loads(webapp.load_demo(NOW, str(tmp_path / "demo")))["ok"]
    e = json.loads(webapp.run(2 * 1024**2))
    rel = next(f["rel"] for f in e["files"] if f["status"] == "삭제 추천")
    webapp.toggle_protect(rel)
    e2 = json.loads(webapp.run(2 * 1024**2))
    assert next(f for f in e2["files"] if f["rel"] == rel)["status"] == "보호"
    webapp.toggle_protect(rel)
    e3 = json.loads(webapp.run(2 * 1024**2))
    assert next(f for f in e3["files"] if f["rel"] == rel)["status"] != "보호"


def test_mode_change(tmp_path):
    webapp.load_demo(NOW, str(tmp_path / "demo"))
    json.loads(webapp.configure(mode="review"))
    assert json.loads(webapp.run(0))["mode"] == "review"


def test_errors(tmp_path):
    (tmp_path / "empty").mkdir()
    assert "error" in json.loads(webapp.load_folder(str(tmp_path / "empty"), NOW))
    assert "error" in json.loads(webapp.run(-1))
    assert webapp.check_upload(300 * 1024**2, 10) and webapp.check_upload(10, 3000)
    assert webapp.check_upload(10, 10) is None


def test_unprotect_folder_frees_files_inside(tmp_path):
    webapp.load_demo(NOW, str(tmp_path / "demo"))
    rel = "Documents/중요/계약서.docx"
    assert next(f for f in json.loads(webapp.run(0))["files"] if f["rel"] == rel)["status"] == "보호"
    webapp.toggle_protect("Documents/중요")
    assert next(f for f in json.loads(webapp.run(0))["files"] if f["rel"] == rel)["status"] == "남김"
