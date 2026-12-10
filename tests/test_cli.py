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


def test_interactive_root_accepts_quotes_and_escapes(tmp_path, monkeypatch):
    build(tmp_path / "my photos", [Spec("a.tmp", size=10)])
    monkeypatch.setenv("HOME", str(tmp_path))
    for typed in [f"'{tmp_path}/my photos'", f"{tmp_path}/my\\ photos", "~/my photos"]:
        answers = iter([typed, "5B"])
        assert main([], input_fn=lambda prompt: next(answers)) == 0


def test_protect_is_repeatable_and_keeps_root(tmp_path, capsys):
    build(tmp_path / "d", [Spec("keep/a.tmp", size=10), Spec("b.tmp", size=10)])
    out = tmp_path / "o.json"
    assert main(["--protect", str(tmp_path / "d" / "keep"), str(tmp_path / "d"),
                 "--target", "5B", "--json", str(out)]) == 0
    items = json.loads(out.read_text())["recommendation"]["items"]
    assert [i["path"].endswith("b.tmp") for i in items] == [True]


def test_bad_depth_message_is_korean(tmp_path, capsys):
    assert main([str(tmp_path), "--target", "1KB", "--depth", "abc"]) == 2
    assert "깊이" in capsys.readouterr().err


def test_eof_at_prompt_returns_2(capsys):
    def eof(prompt):
        raise EOFError
    assert main([], input_fn=eof) == 2
    assert "입력" in capsys.readouterr().err


def test_missing_pillow_install_is_asked(tmp_path, monkeypatch):
    from storage_greedy import similar
    monkeypatch.setattr(similar, "PIL_AVAILABLE", False)
    monkeypatch.setattr(similar, "Image", None)
    build(tmp_path / "d", [Spec("a.tmp", size=10)])
    prompts = []
    assert main([str(tmp_path / "d"), "--target", "5B"],
                input_fn=lambda prompt: prompts.append(prompt) or "n") == 0
    assert len(prompts) == 1 and "Pillow" in prompts[0]
