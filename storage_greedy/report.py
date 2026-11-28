"""터미널 텍스트와 JSON 출력 (SPEC 2장)."""
import json
import os
import unicodedata

from storage_greedy.pipeline import Analysis
from storage_greedy.select import Selection
from storage_greedy.sizes import format_size
from storage_greedy.tree import render_tree, to_flat

NOTE = "용량은 파일의 논리 크기 기준 예상값이며, 실제로 비는 디스크 공간과 다를 수 있습니다 (하드 링크·복제, 압축, 휴지통·스냅샷 등)."


def _rel(a: Analysis, path: str) -> str:
    """루트 기준 상대 경로."""
    return os.path.relpath(path, a.root)


def _display_width(text: str) -> int:
    """터미널에서 차지하는 칸 수 (한글 등 전각 문자는 2칸)."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    """화면 칸 수 기준으로 오른쪽을 공백으로 채운다."""
    return text + " " * (width - _display_width(text))


def reasons_text(a: Analysis, c) -> str:
    """추천 이유 문자열. 중복 사본은 남는 파일을 함께 보여 준다."""
    parts = []
    for r in c.reasons:
        if r == "중복 사본" and c.kept:
            r = f"중복 사본 (남는 파일: {_rel(a, c.kept)})"
        parts.append(r)
    return ", ".join(parts)


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    """' | '로 칸을 나눈 간단한 표 (한글 폭을 고려해 정렬)."""
    widths = [max(_display_width(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    lines = [" | ".join(_pad(str(h), w) for h, w in zip(header, widths))]
    lines.append("-+-".join("-" * w for w in widths))
    lines += [" | ".join(_pad(str(c), w) for c, w in zip(r, widths)) for r in rows]
    return lines


def render_text(a: Analysis, depth: int | None) -> str:
    """분석 결과를 터미널용 한국어 텍스트로 만든다. depth는 트리 출력 깊이(None이면 전체)."""
    out = ["[폴더 트리]"] + render_tree(a.tree, depth) + [""]

    s = a.best
    out.append(f"[추천 삭제 목록] 전략: {s.name}")
    rows = [[_rel(a, c.path), format_size(c.size), f"{c.importance:.2f}", f"{c.loss:.2f}", reasons_text(a, c)]
            for c in s.chosen]
    out += _table(["경로", "크기", "중요도", "삭제 손실", "추천 이유"], rows) if rows else ["(추천할 파일 없음)"]
    out.append(f"예상 확보 용량 {format_size(s.secured)} / 목표 {format_size(a.target)}, 삭제 손실 합 {s.loss:.2f}")
    if not s.reached:
        out.append("목표 확보 불가: 후보를 모두 골라도 목표 용량에 못 미칩니다.")
    out.append("")

    out.append("[전략 비교]")
    out += _table(["전략", "예상 확보 용량", "삭제 손실 합", "초과 확보량", "파일 수", "목표 확보", "선택"],
                  [[x.name, format_size(x.secured), f"{x.loss:.2f}", format_size(x.excess), str(x.count),
                    "예" if x.reached else "아니오", "◀ 추천" if x is s else ""] for x in a.selections])
    out.append("")

    if a.issues:
        out.append(f"[읽지 못한 항목 {len(a.issues)}개]")
        out += [f"  {_rel(a, i.path)} — {i.reason}" for i in a.issues]
        out.append("")
    if a.changed:
        out.append(f"[검사 중 변경된 파일 {len(a.changed)}개] (삭제 후보에서 제외)")
        out += [f"  {_rel(a, c.path)} — {c.what} 변경" for c in a.changed]
        out.append("")
    if a.mode == "review" and a.sim and a.sim.groups:
        out.append(f"[유사 사진 묶음 {len(a.sim.groups)}개 — 직접 확인하세요]")
        for g in a.sim.groups:
            out.append(f"  {_rel(a, g.rep)}")
            out += [f"    ≈ {_rel(a, m)} (거리 {d})" for m, d in g.members]
        out.append("")
    if a.warnings:
        out.append("[경고]")
        out += [f"  {w}" for w in a.warnings]
        out.append("")
    out.append(f"※ {NOTE}")
    return "\n".join(out)


def _selection_dict(s: Selection) -> dict:
    """선택 결과 하나를 JSON용 사전으로."""
    return {"strategy": s.name, "secured": s.secured, "loss": s.loss, "excess": s.excess,
            "count": s.count, "reached": s.reached,
            "items": [{"path": c.path, "size": c.size, "importance": c.importance,
                       "loss": c.loss, "reasons": c.reasons, "kept": c.kept} for c in s.chosen]}


def to_json_dict(a: Analysis) -> dict:
    """분석 결과를 JSON으로 저장할 사전으로 만든다. 트리는 평평한 노드 목록 (결정 22)."""
    review = []
    if a.mode == "review" and a.sim:
        review = [{"rep": g.rep, "members": [{"path": m, "distance": d} for m, d in g.members]}
                  for g in a.sim.groups]
    return {
        "root": a.root, "target": a.target, "mode": a.mode, "T": a.T,
        "tree": to_flat(a.tree),
        "recommendation": _selection_dict(a.best),
        "strategies": [_selection_dict(s) for s in a.selections],
        "issues": [{"path": i.path, "reason": i.reason} for i in a.issues],
        "changed": [{"path": c.path, "what": c.what} for c in a.changed],
        "similar_review": review,
        "warnings": a.warnings,
        "note": NOTE,
    }


def write_json(a: Analysis, path: str) -> None:
    """분석 결과를 JSON 파일로 저장한다."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(to_json_dict(a), f, ensure_ascii=False, indent=2)
