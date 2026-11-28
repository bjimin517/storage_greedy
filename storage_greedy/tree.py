"""폴더 트리와 스택 기반 순회.

재귀를 쓰지 않고 모든 순회를 명시적 스택(파이썬 리스트의 append/pop)으로 한다 (SPEC 결정 1, 21).
"""
from dataclasses import dataclass, field
from typing import Iterator

from storage_greedy.hashtable import HashTable
from storage_greedy.sizes import format_size


@dataclass(eq=False)
class Node:
    """트리의 노드. 폴더면 is_dir=True이고 children에 하위 항목이 있다."""

    name: str
    path: str
    is_dir: bool
    size: int = 0
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = None


def add_child(parent: Node, child: Node) -> None:
    """child를 parent의 자식으로 연결한다."""
    child.parent = parent
    parent.children.append(child)


def compute_sizes(root: Node) -> None:
    """폴더 크기 = 하위 크기의 합을 후위 순서로 계산한다.

    스택에 (노드, 자식 처리 여부)를 넣는다. 처음 꺼내면 '처리 중'으로 다시 넣고 자식들을 넣는다.
    두 번째로 꺼낼 때는 자식이 모두 계산된 뒤이므로 합산한다.
    """
    stack: list[tuple[Node, bool]] = [(root, False)]
    while stack:
        node, children_done = stack.pop()
        if not node.is_dir:
            continue
        if children_done:
            node.size = sum(child.size for child in node.children)
        else:
            stack.append((node, True))
            for child in node.children:
                stack.append((child, False))


def iter_preorder(root: Node) -> Iterator[tuple[Node, int]]:
    """(노드, 깊이)를 전위 순서로 돌려준다. 자식은 저장된 순서대로 나온다."""
    stack: list[tuple[Node, int]] = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        yield node, depth
        # 먼저 나올 자식이 스택 맨 위에 오도록 거꾸로 넣는다
        for child in reversed(node.children):
            stack.append((child, depth + 1))


def count_descendants(node: Node) -> int:
    """node 아래에 있는 모든 항목(폴더와 파일) 수."""
    return sum(1 for _ in iter_preorder(node)) - 1


def _line(node: Node, depth: int) -> str:
    """트리 출력 한 줄."""
    name = node.name + ("/" if node.is_dir else "")
    return f"{'  ' * depth}{name}  {format_size(node.size)}"


def render_tree(root: Node, max_depth: int | None) -> list[str]:
    """트리를 줄 목록으로 만든다. max_depth(루트=0)보다 깊은 항목은 '… 하위 N개'로 줄인다."""
    lines: list[str] = []
    stack: list[tuple[Node, int]] = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        lines.append(_line(node, depth))
        if max_depth is not None and depth >= max_depth:
            if node.children:
                lines.append(f"{'  ' * (depth + 1)}… 하위 {count_descendants(node)}개")
            continue
        for child in reversed(node.children):
            stack.append((child, depth + 1))
    return lines


def to_flat(root: Node) -> list[dict]:
    """트리를 평평한 노드 목록으로 바꾼다 (전위 순서라 부모가 항상 먼저 나온다, 결정 22)."""
    rows = []
    for node, depth in iter_preorder(root):
        rows.append({
            "path": node.path,
            "parent": node.parent.path if node.parent else None,
            "depth": depth,
            "name": node.name,
            "size": node.size,
            "is_dir": node.is_dir,
        })
    return rows


def from_flat(rows: list[dict]) -> Node:
    """평평한 노드 목록을 트리로 되돌린다. 경로 → 노드 해시 테이블로 부모를 찾는다."""
    table = HashTable()
    root: Node | None = None
    for row in rows:
        node = Node(row["name"], row["path"], row["is_dir"], row["size"])
        table.put(node.path, node)
        if row["parent"] is None:
            root = node
        else:
            add_child(table.get(row["parent"]), node)
    if root is None:
        raise ValueError("루트 노드가 없습니다")
    return root
