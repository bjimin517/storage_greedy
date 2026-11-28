"""HTML 빌드 도구 테스트."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "tools")
import build_app  # noqa: E402


def _sources(html: str) -> dict:
    return json.loads(re.search(r'<script id="py-sources" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_build_embeds_all_sources(tmp_path):
    out = tmp_path / "app.html"
    build_app.build("app/template.html", "storage_greedy", str(out))
    html = out.read_text(encoding="utf-8")
    sources = _sources(html)
    for py in Path("storage_greedy").glob("*.py"):
        assert sources[py.name] == py.read_text(encoding="utf-8")
    assert "/*PY_SOURCES*/" not in html and "v314.0.8" in html


def test_committed_app_is_up_to_date(tmp_path):
    out = tmp_path / "app.html"
    build_app.build("app/template.html", "storage_greedy", str(out))
    assert out.read_text(encoding="utf-8") == Path("app/storage_greedy_app.html").read_text(encoding="utf-8")
