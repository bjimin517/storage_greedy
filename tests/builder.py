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


import os
from dataclasses import dataclass
from pathlib import Path

NOW = 1_800_000_000.0  # 테스트에서 '지금'으로 쓰는 고정 시각
DAY = 86400


@dataclass
class Spec:
    """만들 파일 하나: 상대 경로, 내용(없으면 size만큼 고유 바이트), 수정·열람 경과 일수."""

    rel: str
    content: bytes | None = None
    size: int | None = None
    mtime_days: float = 0
    atime_days: float | None = None


def build(root: Path, specs: list[Spec], now: float = NOW) -> None:
    """root 아래에 specs대로 파일을 만들고 수정·열람 시각을 맞춘다 (중복·보호·시각 배치용)."""
    for spec in specs:
        path = Path(root) / spec.rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if spec.content is not None:
            data = spec.content
        else:
            seed = spec.rel.encode("utf-8") + b"|"
            n = spec.size or 0
            data = (seed * (n // len(seed) + 1))[:n]
        path.write_bytes(data)
        atime_days = spec.mtime_days if spec.atime_days is None else spec.atime_days
        os.utime(path, ns=(int((now - atime_days * DAY) * 1e9), int((now - spec.mtime_days * DAY) * 1e9)))


def cand(path: str, size: int, loss: float, requires=()):
    """테스트용 후보 (중요도 = 손실, 이유 없음)."""
    from storage_greedy.candidates import Candidate
    return Candidate(path, size, loss, loss, [], frozenset(requires))
