"""데모 폴더 생성기 테스트 (tmp_path 안에서만)."""
import os

import pytest

from storage_greedy.demo import make_demo
from storage_greedy.pipeline import prepare
from tests.builder import NOW


@pytest.fixture
def demo(tmp_path):
    info = make_demo(str(tmp_path / "demo"), NOW)
    yield info
    os.chmod(os.path.join(info.root, "Downloads", "잠김.bin"), 0o644)   # 테스트 정리: 잠근 파일 권한 복구


def test_demo_covers_every_case(demo):
    p = prepare(demo.root, demo.protect, now=NOW, simulate_change=tuple(demo.simulate_change))
    reasons = {r for c in p.stage1 + p.stage2 for r in c.reasons}
    assert {"중복 사본", "마지막 남은 사본", "유사 사진", "유사 사진 묶음의 대표", "오래됨", "낮은 중요도 유형"} <= reasons
    assert any(f.protected for f in p.files.values())
    assert any(i.reason == "권한 없음" for i in p.issues)
    assert len(p.changed) == 1 and p.simulated
    assert {os.path.basename(e.path) for e in p.excluded} >= {".DS_Store", ".hidden"}
    assert any(f.size == 0 for f in p.files.values())
    assert any("<" in os.path.basename(f.path) for f in p.files.values())   # 특수문자 이름
    assert len(p.stage2) <= 16
    assert any(os.path.basename(os.path.dirname(f.path)) == ".cache" for f in p.files.values())


def test_simulation_repeats_on_every_prepare(demo):
    for _ in range(2):
        p = prepare(demo.root, demo.protect, now=NOW, simulate_change=tuple(demo.simulate_change))
        assert len(p.changed) == 1


def test_demo_can_be_made_twice(demo):
    again = make_demo(demo.root, NOW)
    assert again.root == demo.root


def test_demo_scores_do_not_sit_on_recency_boundaries(demo):
    later = prepare(demo.root, demo.protect, now=NOW + 120, simulate_change=())
    first = prepare(demo.root, demo.protect, now=NOW - 120, simulate_change=())
    assert {p: i.r for p, i in first.imp.items()} == {p: i.r for p, i in later.imp.items()}
