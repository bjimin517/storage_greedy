"""공용 픽스처."""
import pytest

from tests.builder import NOW


@pytest.fixture
def now():
    """테스트용 고정 '지금' 시각."""
    return NOW


@pytest.fixture(scope="module")
def demo_prepared(tmp_path_factory):
    """데모 폴더를 만들고 prepare한 결과 (모듈마다 한 번)."""
    import os

    from storage_greedy.demo import make_demo
    from storage_greedy.pipeline import prepare
    info = make_demo(str(tmp_path_factory.mktemp("demo") / "demo"), NOW)
    yield prepare(info.root, info.protect, now=NOW, simulate_change=tuple(info.simulate_change))
    os.chmod(os.path.join(info.root, "Downloads", "잠김.bin"), 0o644)
