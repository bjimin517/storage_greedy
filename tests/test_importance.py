"""중요도 공식과 설계 기준 C1~C3 테스트."""
import math

from storage_greedy.hashtable import FileInfo, FileTable
from storage_greedy.importance import (W_L, W_R, W_T, importance, location_score,
                                       recency_score, type_score)

D = 86400


def test_recency_boundaries():
    n = 1000 * D
    assert [recency_score(n - d * D, 0, n) for d in (7, 8, 30, 90, 180, 365, 366)] == \
           [100, 80, 80, 60, 40, 20, 10]
    assert recency_score(n - 400 * D, n - 3 * D, n) == 100   # 둘 중 높은 값


def test_type_and_location(tmp_path):
    assert (type_score(".JPG"), type_score(".dmg"), type_score(".xyz")) == (90, 20, 50)
    root = str(tmp_path / "scan")
    assert location_score(f"{root}/Documents/프로젝트/cache/a.bin", root) == 10
    assert location_score(f"{root}/Downloads/x.zip", root) == 30
    assert location_score(f"{root}/misc/x.zip", root) == 50
    assert location_score(str(tmp_path / "Downloads" / "x.zip"), str(tmp_path / "Downloads")) == 30


def test_location_ignores_outside_root():
    assert location_score("/tmp/pytest-1/scan/misc/a.txt", "/tmp/pytest-1/scan") == 50


def w(t, r, l):
    return W_T * t + W_R * r + W_L * l


def test_design_criteria_C1_C3():
    assert w(90, 10, 50) > w(20, 100, 50)                       # C1
    assert W_R > W_L and W_T > W_R                             # C2, 순서
    assert W_L * (80 - 30) > W_R * 20                          # C3
    assert math.isclose(w(90, 10, 100), 68)                    # SPEC 예시: 오래된 사진


def test_importance_and_category(tmp_path):
    root = str(tmp_path)
    info = FileInfo(f"{root}/Pictures/a.jpg", 10, ".jpg", 0, 0, False)
    imp = importance(info, root, 800 * D)
    assert (imp.t, imp.r, imp.l) == (90, 10, 100) and math.isclose(imp.total, 68)
    ft = FileTable()
    ft.add(info)
    ft.add(FileInfo(f"{root}/b.dmg", 1, ".dmg", 0, 0, False))
    assert [f.path for f in ft.by_category("사진")] == [info.path]


def test_location_matches_nfd_korean_folder(tmp_path):
    import unicodedata
    root = str(tmp_path)
    folder = unicodedata.normalize("NFD", "사진")
    assert location_score(f"{root}/{folder}/a.jpg", root) == 100
