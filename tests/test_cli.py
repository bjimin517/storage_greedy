"""명령줄과 대화형 입력 테스트."""
import json

from storage_greedy.cli import main
from tests.builder import Spec, build


def test_args_and_outputs(tmp_path, capsys):
    build(tmp_path / "d", [Spec("a.tmp", size=2048)])
    out = tmp_path / "o.json"
    page = tmp_path / "r.html"
    assert main([str(tmp_path / "d"), "--target", "1KB", "--depth", "all",
                 "--json", str(out), "--html", str(page)]) == 0
    assert json.loads(out.read_text())["target"] == 1024
    assert page.read_text().startswith("<!doctype html>")
    assert "추천 삭제 목록" in capsys.readouterr().out


def test_missing_values_are_asked(tmp_path):
    build(tmp_path / "d", [Spec("a.tmp", size=10)])
    answers = iter([str(tmp_path / "d"), "5B"])
    assert main([], input_fn=lambda prompt: next(answers)) == 0


def test_bad_input_returns_2(tmp_path, capsys):
    assert main([str(tmp_path / "nope"), "--target", "1KB"]) == 2
    assert main([str(tmp_path), "--target", "abc"]) == 2
    assert "오류" in capsys.readouterr().err
