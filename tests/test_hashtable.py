"""체이닝 해시 테이블과 FileTable 테스트."""
from storage_greedy.hashtable import FileInfo, FileTable, HashTable


def test_put_get_and_resize():
    t = HashTable()
    for i in range(1000):
        t.put(f"/k/{i}", i)
    assert len(t) == 1000 and t.get("/k/777") == 777
    assert t.capacity >= 1000 / HashTable.LOAD_FACTOR


def test_overwrite_keeps_len():
    t = HashTable()
    t.put("a", 1)
    t.put("a", 2)
    assert len(t) == 1 and t.get("a") == 2


def test_all_collide_still_works(monkeypatch):
    monkeypatch.setattr(HashTable, "_hash", lambda self, k: 0)
    t = HashTable()
    for k in "abcdef":
        t.put(k, k.upper())
    assert [t.get(k) for k in "abcdef"] == list("ABCDEF")
    assert "z" not in t


def test_hash_is_deterministic():
    assert HashTable()._hash("/a/b") == HashTable()._hash("/a/b")


def test_filetable_queries():
    ft = FileTable()
    ft.add(FileInfo("/r/a.JPG", 5, ".jpg", 0, 0, False))
    ft.add(FileInfo("/r/b.jpg", 9, ".jpg", 0, 0, False))
    ft.add(FileInfo("/r/c.txt", 9, ".txt", 0, 0, False))
    assert [f.path for f in ft.by_ext(".jpg")] == ["/r/a.JPG", "/r/b.jpg"]
    assert [f.path for f in ft.largest(2)] == ["/r/b.jpg", "/r/c.txt"]


def test_long_keys_are_fast():
    import time
    keys = [("/x" * 10000) + str(i) for i in range(3000)]
    start = time.perf_counter()
    t = HashTable()
    for k in keys:
        t.put(k, 1)
    assert all(t.get(k) == 1 for k in keys)
    assert time.perf_counter() - start < 2.0


def test_photo_like_paths_spread_over_buckets():
    t = HashTable()
    for i in range(20000):
        t.put(f"/Users/me/Pictures/2024/IMG_{i:05d}.JPG", i)
    longest = max(len(b) for b in t._buckets)
    assert longest <= 12
