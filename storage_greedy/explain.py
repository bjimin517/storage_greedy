"""시각화 화면이 그릴 내용을 JSON으로 만든다. 계산은 기존 모듈을 그대로 쓰고, 여기서는 모으기만 한다."""
import os

from storage_greedy.exhaustive import MAX_FILES, exhaustive
from storage_greedy.html_report import treemap_rects
from storage_greedy.importance import W_L, W_R, W_T, category_of
from storage_greedy.pipeline import Prepared
from storage_greedy.report import NOTE
from storage_greedy.select import Selection, best, compare, run_strategies, select_stage1
from storage_greedy.tree import to_flat

AUTO_EXHAUSTIVE = 16  # 2단계 후보가 이 수 이하면 완전탐색을 자동으로 돌린다 (그 위로는 버튼)
TREEMAP_W, TREEMAP_H = 960, 480


def _rel_fn(root: str):
    """루트 기준 상대 경로('/' 구분)를 돌려주는 함수."""
    def rel(path: str) -> str:
        return os.path.relpath(path, root).replace(os.sep, "/")
    return rel


def _metrics(s: Selection) -> dict:
    """선택 결과의 숫자들."""
    return {"secured": s.secured, "loss": s.loss, "excess": s.excess, "count": s.count, "reached": s.reached}


def _exhaustive_part(p: Prepared, first: list, need: int, target: int, best_sel: Selection,
                     run_exhaustive: bool | None, rel) -> dict:
    """완전탐색 결과. 후보 수에 따라 자동 실행 / 버튼 대기 / 생략."""
    n = len(p.stage2)
    if n > MAX_FILES:
        return {"status": "skipped", "n": n}
    run = (n <= AUTO_EXHAUSTIVE) if run_exhaustive is None else run_exhaustive
    if not run:
        return {"status": "button", "n": n}
    picked = exhaustive(p.stage2, need) if need > 0 else []
    sel = Selection("완전탐색(최적)", first + picked, target)
    return {"status": "done", "n": n, "rels": [rel(c.path) for c in picked], **_metrics(sel),
            "same_as_best": compare(sel, best_sel) == 0}


def explain(p: Prepared, target: int, run_exhaustive: bool | None = None) -> dict:
    """목표 용량 target에 대한 선택·평가 결과와 화면에 필요한 모든 정보를 dict로 만든다."""
    rel = _rel_fn(p.root)
    selections = run_strategies(p.stage1, p.stage2, target)
    best_sel = best(selections)
    first = select_stage1(p.stage1, target)
    need = max(0, target - sum(c.size for c in first))

    chosen = {c.path for c in best_sel.chosen}
    cands = {c.path: c for c in p.stage1 + p.stage2}
    stage_of = {c.path: 1 for c in p.stage1} | {c.path: 2 for c in p.stage2}
    changed = {c.path: c for c in p.changed}
    issue_reason = {i.path: i.reason for i in p.issues}

    dup_index = {path: i for i, group in enumerate(p.dup.groups) for path in group}
    sim_index = {}
    for i, g in enumerate(p.sim.groups):
        sim_index[g.rep] = i
        for m, _ in g.members:
            sim_index[m] = i

    files = []
    for info in sorted(p.files.values(), key=lambda f: f.path):
        path = info.path
        imp = p.imp[path]
        if path in chosen:
            status = "삭제 추천"
        elif path in changed:
            status = "검사 중 변경"
        elif path in p.unreadable:
            status = "읽기 실패"
        elif info.protected:
            status = "보호"
        else:
            status = "남김"
        cand = cands.get(path)
        if cand is not None:
            reasons = list(cand.reasons)
        elif info.protected:
            reasons = ["보호"]
        elif path in changed:
            reasons = [f"검사 중 {changed[path].what} 변경"]
        elif path in p.unreadable:
            reasons = [issue_reason.get(path, "읽기 실패")]
        elif info.size == 0:
            reasons = ["크기 0: 지워도 공간이 생기지 않음"]
        else:
            reasons = []
        kept = p.dup.kept_of.get(path)
        files.append({
            "path": path, "rel": rel(path), "name": os.path.basename(path), "size": info.size,
            "category": category_of(info.ext), "status": status, "stage": stage_of.get(path),
            "reasons": reasons, "kept_rel": rel(kept) if kept else None,
            "importance": {"total": imp.total, "t": imp.t, "r": imp.r, "l": imp.l,
                           "wt": W_T * imp.t, "wr": W_R * imp.r, "wl": W_L * imp.l},
            "loss": cand.loss if cand is not None else None,
            "protected": info.protected, "dup_group": dup_index.get(path),
            "similar_group": sim_index.get(path), "simulated": path in p.simulated,
        })

    # 트리: 평평한 노드 목록 + 분석 제외 항목
    tree = []
    depth_of = {}
    for row in to_flat(p.tree):
        depth_of[row["path"]] = row["depth"]
        tree.append({**row, "rel": rel(row["path"]), "parent_rel": rel(row["parent"]) if row["parent"] else None,
                     "excluded": False})
    for e in p.excluded:
        tree.append({"path": e.path, "rel": rel(e.path), "parent": e.parent, "parent_rel": rel(e.parent),
                     "depth": depth_of.get(e.parent, 0) + 1, "name": os.path.basename(e.path),
                     "size": None, "is_dir": e.is_dir, "excluded": True})

    treemap = [{"rel": rel(n.path), "x": x, "y": y, "w": w, "h": h, "is_dir": n.is_dir}
               for n, x, y, w, h in treemap_rects(p.tree, 0, 0, TREEMAP_W, TREEMAP_H)]

    # 중복: 같은 크기 묶음 → 같은 해시 묶음
    by_size: dict[int, list[str]] = {}
    for info in p.files.values():
        if info.size > 0:
            by_size.setdefault(info.size, []).append(rel(info.path))
    size_groups = [{"size": size, "rels": sorted(rels)} for size, rels in sorted(by_size.items()) if len(rels) >= 2]
    dup_groups = []
    for group in p.dup.groups:
        kept = next((p.dup.kept_of[x] for x in group if x in p.dup.kept_of), None)
        dup_groups.append({"hash8": p.dup.hashes[group[0]][:8], "rels": [rel(x) for x in group],
                           "kept_rel": rel(kept) if kept else None})

    similar = {"T": p.T, "groups": []}
    for g in p.sim.groups:
        members = [g.rep] + [m for m, _ in g.members]
        similar["groups"].append({
            "rep_rel": rel(g.rep),
            "members": [{"rel": rel(m), "distance": d} for m, d in g.members],
            "bits": {rel(x): format(p.sim.hashes[x], "064b") for x in members},
        })

    return {
        "target": target, "mode": p.mode, "T": p.T,
        "root_name": os.path.basename(p.root), "total_size": p.tree.size,
        "files": files, "tree": tree, "treemap": treemap,
        "treemap_size": {"w": TREEMAP_W, "h": TREEMAP_H},
        "dup": {"size_groups": size_groups, "groups": dup_groups},
        "similar": similar,
        "stage1": {"order": [rel(c.path) for c in first], "secured": sum(c.size for c in first)},
        "need": need,
        "strategies": [{"name": s.name, "stage2_order": [rel(c.path) for c in s.chosen[len(first):]],
                        **_metrics(s)} for s in selections],
        "best": best_sel.name,
        "exhaustive": _exhaustive_part(p, first, need, target, best_sel, run_exhaustive, rel),
        "issues": [{"rel": rel(i.path), "reason": i.reason} for i in p.issues],
        "changed": [{"rel": rel(c.path), "what": c.what, "simulated": c.path in p.simulated} for c in p.changed],
        "excluded_count": len(p.excluded),
        "warnings": p.warnings, "note": NOTE,
    }
