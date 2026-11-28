"""HTML 리포트 테스트."""
import math

from storage_greedy.html_report import build_html, treemap_rects
from storage_greedy.pipeline import analyze
from storage_greedy.tree import Node, add_child, compute_sizes
from tests.builder import NOW, Spec, build, chain_tree


def test_treemap_areas_proportional():
    root = Node("r", "/r", True)
    add_child(root, Node("a", "/r/a", False, size=30))
    add_child(root, Node("b", "/r/b", False, size=10))
    compute_sizes(root)
    areas = {n.name: w * h for n, x, y, w, h in treemap_rects(root, 0, 0, 400, 100) if not n.is_dir}
    assert math.isclose(areas["a"] / areas["b"], 3.0)


def test_treemap_deep_no_recursion():
    root = chain_tree(5000)
    compute_sizes(root)
    assert len(treemap_rects(root, 0, 0, 800, 600)) >= 1


def test_html_escapes_and_has_svg(tmp_path):
    build(tmp_path, [Spec("<b>.txt", size=100)])
    html = build_html(analyze(str(tmp_path), 50, [], now=NOW))
    assert "<svg" in html and "&lt;b&gt;.txt" in html and "<b>.txt" not in html


def test_treemap_skips_subpixel_cells():
    root = Node("r", "/r", True)
    add_child(root, Node("big", "/r/big", False, size=10**7))
    for i in range(20000):
        add_child(root, Node(f"t{i}", f"/r/t{i}", False, size=1))
    compute_sizes(root)
    rects = treemap_rects(root, 0, 0, 960, 480)
    assert len(rects) < 100 and any(n.name == "big" for n, *_ in rects)
