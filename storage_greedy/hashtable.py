"""체이닝 방식으로 직접 구현한 해시 테이블과, 파일 정보를 담는 FileTable.

- 버킷 배열의 각 칸은 [키, 값] 쌍의 리스트다(체이닝). 같은 칸에 키가 여럿 오면 리스트에 이어 붙인다.
- 원소 수 / 버킷 수가 LOAD_FACTOR(0.75)를 넘으면 버킷 수를 2배로 늘리고 모든 원소를 다시 배치한다.
- 문자열 해시는 다항식 해시를 쓴다. 파이썬 hash()는 실행마다 값이 달라
  순회 순서가 바뀌므로, 결과가 항상 같도록 하기 위해서다.
- 각 원소는 [키, 값, 해시값]으로 저장해, 버킷을 늘릴 때 해시를 다시 계산하지 않는다.
- 버킷 수는 항상 2의 거듭제곱이고, 버킷 번호는 '피보나치 해싱'(해시 × 홀수 상수의 상위 비트)으로 정한다.
  해시를 버킷 수로 그냥 나누면 하위 비트만 쓰게 되는데, 256진 다항식의 하위 비트는 경로 끝 몇 글자
  (".JPG" 같은 확장자)로만 정해져 키가 몇 개 버킷에 몰린다.
"""
from dataclasses import dataclass
from typing import Any, Iterator

_MOD = 2**61 - 1  # 메르센 소수: 다항식 해시를 나누는 큰 소수
_GOLDEN = 0x9E3779B97F4A7C15  # 2^64 / 황금비에 가까운 홀수: 피보나치 해싱 곱셈 상수
_MASK64 = (1 << 64) - 1


class HashTable:
    """문자열 키 → 값을 저장하는 체이닝 해시 테이블."""

    LOAD_FACTOR = 0.75

    def __init__(self, capacity: int = 8) -> None:
        """버킷 capacity개(2의 거듭제곱으로 올림)로 빈 테이블을 만든다."""
        size = 1
        while size < capacity:
            size *= 2
        self._buckets: list[list[list[Any]]] = [[] for _ in range(size)]
        self._size = 0

    @property
    def capacity(self) -> int:
        """현재 버킷 수."""
        return len(self._buckets)

    def _hash(self, key: str) -> int:
        """다항식 해시: UTF-8 바이트 b0, b1, …, bn을 256진수 b0·256^n + … + bn으로 보고 큰 소수로 나눈 나머지.

        h = h * 256 + b 를 바이트마다 반복한 것과 같은 값이다. 경로가 수만 자로 길어질 수 있어
        한 글자씩 파이썬 반복문을 돌리는 대신 int.from_bytes로 한 번에 계산한다.
        """
        return int.from_bytes(key.encode("utf-8"), "big") % _MOD

    def _slot(self, h: int, capacity: int) -> int:
        """버킷 번호: (h × 황금비 상수)를 64비트로 자른 값의 상위 log2(capacity) 비트."""
        bits = capacity.bit_length() - 1
        return ((h * _GOLDEN) & _MASK64) >> (64 - bits) if bits else 0

    def put(self, key: str, value: Any) -> None:
        """키에 값을 저장한다. 이미 있으면 값을 바꾼다."""
        h = self._hash(key)
        bucket = self._buckets[self._slot(h, self.capacity)]
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return
        bucket.append([key, value, h])
        self._size += 1
        if self._size / self.capacity > self.LOAD_FACTOR:
            self._resize(self.capacity * 2)

    def _resize(self, new_capacity: int) -> None:
        """버킷 수를 바꾸고, 저장해 둔 해시값으로 모든 원소를 새 버킷에 다시 넣는다."""
        old = self._buckets
        self._buckets = [[] for _ in range(new_capacity)]
        for bucket in old:
            for entry in bucket:
                self._buckets[self._slot(entry[2], new_capacity)].append(entry)

    def _find(self, key: str) -> list[Any] | None:
        """키의 [키, 값, 해시값] 항목을 찾는다. 없으면 None."""
        for entry in self._buckets[self._slot(self._hash(key), self.capacity)]:
            if entry[0] == key:
                return entry
        return None

    def get(self, key: str, default: Any = None) -> Any:
        """키의 값을 돌려준다. 없으면 default."""
        entry = self._find(key)
        return default if entry is None else entry[1]

    def __contains__(self, key: str) -> bool:
        """키가 있는지 확인한다."""
        return self._find(key) is not None

    def __len__(self) -> int:
        """저장된 원소 수."""
        return self._size

    def items(self) -> Iterator[tuple[str, Any]]:
        """(키, 값)을 버킷 순서대로 돌려준다."""
        for bucket in self._buckets:
            for key, value, _ in bucket:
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

    def by_category(self, category: str) -> list[FileInfo]:
        """파일 종류 분류(예: '사진')가 같은 파일들을 경로순으로 돌려준다."""
        from storage_greedy.importance import category_of  # 순환 import를 피하려고 여기서 가져온다
        return sorted((f for f in self.values() if category_of(f.ext) == category), key=lambda f: f.path)
