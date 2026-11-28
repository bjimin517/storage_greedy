"""용량 문자열 해석·표시 테스트."""
import pytest

from storage_greedy.sizes import format_size, parse_size


def test_parse_size_units():
    assert parse_size("5GB") == 5 * 1024**3
    assert parse_size("1.5 mb") == int(1.5 * 1024**2)
    assert parse_size("10K") == 10 * 1024
    assert parse_size("100") == 100


@pytest.mark.parametrize("bad", ["abc", "-1GB", "0", "", "5XB"])
def test_parse_size_rejects(bad):
    with pytest.raises(ValueError):
        parse_size(bad)


def test_format_size():
    assert format_size(512) == "512 B"
    assert format_size(1536) == "1.5 KB"
    assert format_size(5 * 1024**3) == "5.0 GB"
