"""공용 픽스처."""
import pytest

from tests.builder import NOW


@pytest.fixture
def now():
    """테스트용 고정 '지금' 시각."""
    return NOW
