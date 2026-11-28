"""테스트용 자료 생성기 (메모리 트리, 가짜 폴더)."""
from storage_greedy.tree import Node, add_child


def chain_tree(depth: int) -> Node:
    """메모리 위에 깊이 depth인 폴더 사슬을 만들고 맨 끝 폴더에 1바이트 파일 f를 둔다."""
    root = node = Node("d0", "/d0", True)
    for i in range(1, depth):
        child = Node(f"d{i}", f"{node.path}/d{i}", True)
        add_child(node, child)
        node = child
    add_child(node, Node("f", node.path + "/f", False, size=1))
    return root
