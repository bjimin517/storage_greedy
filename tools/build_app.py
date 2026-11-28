"""시각화 페이지 빌드: app/template.html에 storage_greedy 패키지 소스를 넣어 HTML 한 파일을 만든다.

사용법 (프로젝트 루트에서): python tools/build_app.py
파이썬 코드를 고치면 다시 빌드해야 한다 (tests/test_build_app.py가 최신인지 확인한다).
"""
import json
import os
import sys

PLACEHOLDER = "/*PY_SOURCES*/null"


def build(template: str, package_dir: str, out: str) -> None:
    """template의 자리표시를 {파일 이름: 소스} JSON으로 바꿔 out에 쓴다."""
    sources = {}
    for name in sorted(os.listdir(package_dir)):
        if name.endswith(".py"):
            with open(os.path.join(package_dir, name), encoding="utf-8") as f:
                sources[name] = f.read()
    payload = json.dumps(sources, ensure_ascii=False).replace("</", "<\\/")  # <script> 안에서 끝나지 않게
    with open(template, encoding="utf-8") as f:
        html = f.read()
    if html.count(PLACEHOLDER) != 1:
        raise ValueError("템플릿에 자리표시가 정확히 하나 있어야 합니다")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(html.replace(PLACEHOLDER, payload))


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    build(os.path.join(root, "app", "template.html"), os.path.join(root, "storage_greedy"),
          os.path.join(root, "app", "storage_greedy_app.html"))
    print("만들었습니다: app/storage_greedy_app.html", file=sys.stderr)
