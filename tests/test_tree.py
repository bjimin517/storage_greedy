"""스택 기반 트리 순회 테스트."""
from storage_greedy.tree import compute_sizes, from_flat, iter_preorder, render_tree, to_flat
from tests.builder import chain_tree as chain


def test_deep_tree_5000_no_recursion():
    root = chain(5000)
    compute_sizes(root)
    assert root.size == 1
    assert len(render_tree(root, None)) == 5001
    back = from_flat(to_flat(root))
    assert [(n.path, n.size, d) for n, d in iter_preorder(back)] == \
           [(n.path, n.size, d) for n, d in iter_preorder(root)]


def test_flat_parent_before_child():
    rows = to_flat(chain(3))
    seen = set()
    for r in rows:
        assert r["parent"] is None or r["parent"] in seen
        seen.add(r["path"])


def test_render_depth_cut():
    root = chain(5)
    compute_sizes(root)
    lines = render_tree(root, 2)
    assert len(lines) == 4 and "… 하위 3개" in lines[-1]
