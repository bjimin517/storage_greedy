"""브라우저로 여는 단일 HTML 리포트 (SPEC 2장, 결정 18).

SVG는 표준 라이브러리 문자열로 직접 만든다. 트리맵 배치도 스택으로 한다 (결정 21).
"""
import base64
import html
import io
import os

from storage_greedy import similar
from storage_greedy.pipeline import Analysis
from storage_greedy.report import NOTE, reasons_text
from storage_greedy.sizes import format_size
from storage_greedy.tree import Node

_PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#9c755f"]


def treemap_rects(root: Node, x: float, y: float, w: float, h: float) -> list[tuple[Node, float, float, float, float]]:
    """slice-and-dice 트리맵: 깊이가 짝수면 가로로, 홀수면 세로로 크기 비율대로 나눈다.

    (노드, x, y, 너비, 높이) 목록을 돌려준다. 너비나 높이가 1px보다 작은 칸은 넣지 않는다.
    """
    rects = []
    stack = [(root, x, y, w, h, 0)]
    while stack:
        node, nx, ny, nw, nh, depth = stack.pop()
        rects.append((node, nx, ny, nw, nh))
        children = [c for c in node.children if c.size > 0]
        if not node.is_dir or not children or node.size <= 0 or nw < 1 or nh < 1:
            continue
        offset = 0.0
        for child in children:
            share = child.size / node.size
            if depth % 2 == 0:
                cx, cy, cw, ch = nx + offset * nw, ny, share * nw, nh
            else:
                cx, cy, cw, ch = nx, ny + offset * nh, nw, share * nh
            offset += share
            if cw < 1 or ch < 1:
                continue  # 1px보다 좁은 칸은 그리지 않는다 (파일이 아주 많을 때 HTML이 커지지 않게)
            stack.append((child, cx, cy, cw, ch, depth + 1))
    return rects


def _treemap_svg(a: Analysis) -> str:
    """폴더 용량 트리맵 SVG."""
    width, height = 960, 480
    chosen = {c.path for c in a.best.chosen}
    parts = [f'<svg viewBox="0 0 {width} {height}" class="treemap" role="img" aria-label="폴더 용량 트리맵">']
    for node, x, y, w, h in treemap_rects(a.tree, 0, 0, width, height):
        if node.is_dir:
            continue
        color = "#e15759" if node.path in chosen else _PALETTE[sum(map(ord, os.path.splitext(node.name)[1])) % len(_PALETTE)]
        label = html.escape(os.path.relpath(node.path, a.root))
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{color}" '
                     f'stroke="#fff" stroke-width="0.5"><title>{label} — {format_size(node.size)}</title></rect>')
        if w > 70 and h > 16:
            parts.append(f'<text x="{x + 4:.1f}" y="{y + 13:.1f}" class="tm-label">{html.escape(node.name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _bars_svg(a: Analysis) -> str:
    """전략별 삭제 손실 합 막대그래프 SVG."""
    rows = a.selections
    top = max((s.loss for s in rows), default=0) or 1
    bar_h, gap, left, width = 28, 12, 150, 600
    height = len(rows) * (bar_h + gap) + gap
    parts = [f'<svg viewBox="0 0 {left + width + 120} {height}" role="img" aria-label="전략별 삭제 손실 합">']
    for i, s in enumerate(rows):
        y = gap + i * (bar_h + gap)
        w = width * s.loss / top
        color = "#4e79a7" if s is a.best else "#bab0ac"
        parts.append(f'<text x="{left - 8}" y="{y + 19}" text-anchor="end">{html.escape(s.name)}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="{color}" rx="3"/>')
        status = "" if s.reached else " (목표 미달)"
        parts.append(f'<text x="{left + w + 8:.1f}" y="{y + 19}">{s.loss:.2f}{status}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _thumbnail(path: str) -> str:
    """사진을 128px 썸네일로 줄여 base64 PNG 데이터 URL로 만든다 (실패하면 빈 문자열)."""
    if not similar.PIL_AVAILABLE:
        return ""
    try:
        with similar.Image.open(path) as img:
            img.thumbnail((128, 128))
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
    except (OSError, ValueError):
        return ""
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _review_html(a: Analysis) -> str:
    """review 모드의 유사 사진 묶음 (썸네일)."""
    if a.mode != "review" or not a.sim or not a.sim.groups:
        return ""
    parts = ["<h2>유사 사진 묶음 — 직접 확인하세요</h2>"]
    for g in a.sim.groups:
        parts.append('<div class="group">')
        for path, label in [(g.rep, "대표")] + [(m, f"거리 {d}") for m, d in g.members]:
            src = _thumbnail(path)
            img = f'<img src="{src}" alt="">' if src else ""
            parts.append(f'<figure>{img}<figcaption>{html.escape(os.path.relpath(path, a.root))}'
                         f"<br>{label}</figcaption></figure>")
        parts.append("</div>")
    return "".join(parts)


def build_html(a: Analysis) -> str:
    """분석 결과로 단일 HTML 문서를 만든다."""
    s = a.best
    rows = "".join(
        f"<tr><td>{html.escape(os.path.relpath(c.path, a.root))}</td><td>{format_size(c.size)}</td>"
        f"<td>{c.importance:.2f}</td><td>{c.loss:.2f}</td><td>{html.escape(reasons_text(a, c))}</td></tr>"
        for c in s.chosen)
    status = "" if s.reached else '<p class="warn">목표 확보 불가: 후보를 모두 골라도 목표 용량에 못 미칩니다.</p>'
    issues = "".join(f"<li>{html.escape(os.path.relpath(i.path, a.root))} — {html.escape(i.reason)}</li>"
                     for i in a.issues)
    changed = "".join(f"<li>{html.escape(os.path.relpath(c.path, a.root))} — {html.escape(c.what)} 변경</li>"
                      for c in a.changed)
    warnings = "".join(f"<li>{html.escape(w)}</li>" for w in a.warnings)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>저장공간 확보 추천</title>
<style>
body{{font-family:-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;margin:24px auto;max-width:1000px;color:#222}}
h1{{font-size:22px}} h2{{font-size:17px;margin-top:28px}}
table{{border-collapse:collapse;width:100%;font-size:14px}} td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}
svg{{width:100%;height:auto;font-size:13px}} .tm-label{{font-size:11px;fill:#fff}}
.warn{{color:#b23}} .note{{color:#666;font-size:13px}} .group{{display:flex;flex-wrap:wrap;gap:12px}}
figure{{margin:0;width:140px;font-size:12px}} img{{max-width:128px;display:block}}
</style></head><body>
<h1>저장공간 확보 추천</h1>
<p>폴더: {html.escape(a.root)} · 목표 {format_size(a.target)} · 추천 전략: {html.escape(s.name)}</p>
<h2>폴더 용량 트리맵 (빨간색 = 삭제 추천)</h2>
{_treemap_svg(a)}
<h2>추천 삭제 목록</h2>
<table><tr><th>경로</th><th>크기</th><th>중요도</th><th>삭제 손실</th><th>추천 이유</th></tr>{rows}</table>
<p>예상 확보 용량 {format_size(s.secured)} / 목표 {format_size(a.target)}, 삭제 손실 합 {s.loss:.2f}</p>
{status}
<h2>전략별 삭제 손실 합</h2>
{_bars_svg(a)}
{_review_html(a)}
{f"<h2>읽지 못한 항목</h2><ul>{issues}</ul>" if issues else ""}
{f"<h2>검사 중 변경된 파일 (후보에서 제외)</h2><ul>{changed}</ul>" if changed else ""}
{f"<h2>경고</h2><ul>{warnings}</ul>" if warnings else ""}
<p class="note">※ {html.escape(NOTE)} 이 프로그램은 파일을 지우지 않고 추천만 합니다.</p>
</body></html>"""


def write_html(a: Analysis, path: str) -> None:
    """HTML 리포트를 파일로 저장한다."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_html(a))
