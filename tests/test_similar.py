"""dHash 유사 사진 테스트 (이미지는 tmp_path에 코드로 생성)."""
import os

from PIL import Image

from storage_greedy import similar
from storage_greedy.scan import scan
from storage_greedy.similar import dhash, find_similar, group_similar, hamming


def gradient(path, w=64, h=64, flip=False):
    img = Image.new("L", (w, h))
    img.putdata([(255 - x * 4 if flip else x * 4) for y in range(h) for x in range(w)])
    img.save(path)


def test_hamming():
    assert hamming(0b1011, 0b0001) == 2 and hamming(5, 5) == 0


def test_dhash_exact(tmp_path):
    gradient(tmp_path / "g.png")
    gradient(tmp_path / "f.png", flip=True)
    assert dhash(str(tmp_path / "g.png")) == 0
    assert hamming(dhash(str(tmp_path / "g.png")), dhash(str(tmp_path / "f.png"))) == 64


def test_group_no_chaining():
    h = {"A": 0b0, "B": 0b111, "C": 0b111111}          # A-B 3, B-C 3, A-C 6
    groups = group_similar(["A", "B", "C"], h, priority=lambda p: (p,), T=3)
    assert [(g.rep, g.members) for g in groups] == [("A", [("B", 3)])]


def test_unreadable_image_reported(tmp_path):
    (tmp_path / "bad.jpg").write_bytes(b"not an image")
    gradient(tmp_path / "g.png")
    r = scan(str(tmp_path), [])
    res = find_similar(r.files, lambda p: 50.0, exclude=set())
    assert [os.path.basename(i.path) for i in res.failed] == ["bad.jpg"]


def test_without_pillow_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(similar, "PIL_AVAILABLE", False)
    gradient(tmp_path / "g.png")
    res = find_similar(scan(str(tmp_path), []).files, lambda p: 50.0, exclude=set())
    assert res.skipped and res.groups == []


def test_resized_copy_grouped_with_original_as_rep(tmp_path):
    gradient(tmp_path / "big.png", 128, 128)
    gradient(tmp_path / "small.png", 32, 32)
    res = find_similar(scan(str(tmp_path), []).files, lambda p: 50.0, exclude=set())
    assert [(os.path.basename(g.rep), [os.path.basename(m) for m, _ in g.members]) for g in res.groups] == \
           [("big.png", ["small.png"])]


def test_similar_hashes_kept(tmp_path):
    gradient(tmp_path / "g.png")
    res = find_similar(scan(str(tmp_path), []).files, lambda p: 50.0, exclude=set())
    assert list(res.hashes.values()) == [0]
