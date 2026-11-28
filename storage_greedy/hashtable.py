"""체이닝 방식으로 직접 구현한 해시 테이블과, 파일 정보를 담는 FileTable.

- 버킷 배열의 각 칸은 [키, 값] 쌍의 리스트다(체이닝). 같은 칸에 키가 여럿 오면 리스트에 이어 붙인다.
- 원소 수 / 버킷 수가 LOAD_FACTOR(0.75)를 넘으면 버킷 수를 2배로 늘리고 모든 원소를 다시 배치한다.
- 문자열 해시는 직접 만든 다항식 해시를 쓴다. 파이썬 hash()는 실행마다 값이 달라
  순회 순서가 바뀌므로, 결과가 항상 같도록 하기 위해서다.
"""
from dataclasses import dataclass
from typing import Any, Iterator

_MOD = 2**61 - 1  # 메르센 소수: 다항식 해시를 나누는 큰 소수


class HashTable:
    """문자열 키 → 값을 저장하는 체이닝 해시 테이블."""

    LOAD_FACTOR = 0.75

    def __init__(self, capacity: int = 8) -> None:
        """버킷 capacity개로 빈 테이블을 만든다."""
        self._buckets: list[list[list[Any]]] = [[] for _ in range(capacity)]
        self._size = 0

    @property
    def capacity(self) -> int:
        """현재 버킷 수."""
        return len(self._buckets)

    def _hash(self, key: str) -> int:
        """다항식 해시: h = h * 31 + 문자 코드 (큰 소수로 나눈 나머지)."""
        h = 0
        for ch in key:
            h = (h * 31 + ord(ch)) % _MOD
        return h

    def _index(self, key: str) -> int:
        """키가 들어갈 버킷 번호."""
        return self._hash(key) % self.capacity

    def put(self, key: str, value: Any) -> None:
        """키에 값을 저장한다. 이미 있으면 값을 바꾼다."""
        bucket = self._buckets[self._index(key)]
        for pair in bucket:
            if pair[0] == key:
                pair[1] = value
                return
        bucket.append([key, value])
        self._size += 1
        if self._size / self.capacity > self.LOAD_FACTOR:
            self._resize(self.capacity * 2)

    def _resize(self, new_capacity: int) -> None:
        """버킷 수를 바꾸고 모든 원소를 새 버킷에 다시 넣는다."""
        old = self._buckets
        self._buckets = [[] for _ in range(new_capacity)]
        for bucket in old:
            for key, value in bucket:
                self._buckets[self._index(key)].append([key, value])

    def get(self, key: str, default: Any = None) -> Any:
        """키의 값을 돌려준다. 없으면 default."""
        for k, v in self._buckets[self._index(key)]:
            if k == key:
                return v
        return default

    def __contains__(self, key: str) -> bool:
        """키가 있는지 확인한다."""
        return any(k == key for k, _ in self._buckets[self._index(key)])

    def __len__(self) -> int:
        """저장된 원소 수."""
        return self._size

    def items(self) -> Iterator[tuple[str, Any]]:
        """(키, 값)을 버킷 순서대로 돌려준다."""
        for bucket in self._buckets:
            for key, value in bucket:
                yield key, value

    def keys(self) -> Iterator[str]:
        """키를 버킷 순서대로 돌려준다."""
        for key, _ in self.items():
            yield key

    def values(self) -> Iterator[Any]:
        """값을 버킷 순서대로 돌려준다."""
        for _, value in self.items():
            yield value


@dataclass
class FileInfo:
    """파일 하나의 정보 (확장자는 소문자)."""

    path: str
    size: int
    ext: str
    mtime: float
    atime: float
    protected: bool
    is_dup: bool = False


class FileTable(HashTable):
    """경로 → FileInfo 해시 테이블과 조회 기능."""

    def add(self, info: FileInfo) -> None:
        """파일 정보를 경로를 키로 넣는다."""
        self.put(info.path, info)

    def by_ext(self, ext: str) -> list[FileInfo]:
        """확장자가 같은 파일들을 경로순으로 돌려준다."""
        ext = ext.lower()
        return sorted((f for f in self.values() if f.ext == ext), key=lambda f: f.path)

    def largest(self, k: int) -> list[FileInfo]:
        """크기가 큰 파일 k개 (같으면 경로순)."""
        return sorted(self.values(), key=lambda f: (-f.size, f.path))[:k]
