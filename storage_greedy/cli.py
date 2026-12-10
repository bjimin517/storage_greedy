"""명령줄 인자 + 빠진 값만 대화형으로 묻는 입력 (결정 18)."""
import argparse
import os
import re
import sys
from typing import Callable

from storage_greedy.html_report import write_html
from storage_greedy.pipeline import analyze
from storage_greedy.report import render_text, write_json
from storage_greedy.similar import offer_pillow_install
from storage_greedy.sizes import parse_size


def parse_args(argv: list[str]) -> argparse.Namespace:
    """명령줄 인자를 해석한다."""
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="목표 용량을 확보할 삭제 후보를 추천합니다. 파일을 지우지는 않습니다.")
    parser.add_argument("root", nargs="?", help="스캔할 루트 폴더")
    parser.add_argument("--target", help="확보하고 싶은 용량 (예: 5GB, 500MB)")
    parser.add_argument("--protect", action="append", default=[],
                        help="보호할 파일·폴더 경로 (여러 개면 --protect를 반복)")
    parser.add_argument("--similar", choices=["auto", "review"], default="auto", help="유사 사진 처리 모드")
    parser.add_argument("--depth", default="3", help="화면에 보여 줄 트리 깊이 (정수 또는 all)")
    parser.add_argument("--json", help="결과를 저장할 JSON 파일")
    parser.add_argument("--html", help="결과를 저장할 HTML 파일")
    return parser.parse_args(argv)


def _depth(text: str) -> int | None:
    """--depth 값을 정수(또는 all이면 None)로 바꾼다."""
    if text.lower() == "all":
        return None
    if not text.isdigit():
        raise ValueError(f"깊이는 0 이상의 정수 또는 all이어야 합니다: {text!r}")
    return int(text)


def clean_path(text: str) -> str:
    """입력한 경로를 정리한다: 앞뒤 공백, 감싼 따옴표, 터미널에 끌어다 놓을 때 생기는 '\\ ' 이스케이프, ~."""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    else:
        text = re.sub(r"\\(.)", r"\1", text)
    return os.path.expanduser(text)


def main(argv: list[str] | None = None, input_fn: Callable[[str], str] = input) -> int:
    """프로그램 진입점. 성공하면 0, 입력 오류면 2를 돌려준다."""
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        root = clean_path(args.root or input_fn("스캔할 폴더 경로: "))
        target_text = args.target or input_fn("확보하고 싶은 용량 (예: 5GB): ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n오류: 입력이 끝나 프로그램을 종료합니다.", file=sys.stderr)
        return 2
    try:
        target = parse_size(target_text)
        depth = _depth(args.depth)
        protect = [clean_path(p) for p in args.protect]
        if os.path.isdir(root):          # 폴더가 맞을 때만, Pillow가 없으면 설치할지 묻는다 (거절하면 유사 사진만 건너뜀)
            offer_pillow_install(input_fn)
        result = analyze(root, target, protect, args.similar)
    except ValueError as error:
        print(f"오류: {error}", file=sys.stderr)
        return 2
    print(render_text(result, depth))
    if args.json:
        write_json(result, args.json)
        print(f"JSON 저장: {args.json}")
    if args.html:
        write_html(result, args.html)
        print(f"HTML 저장: {args.html}")
    return 0
