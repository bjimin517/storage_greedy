"""용량 문자열을 바이트 수로 바꾸고, 바이트 수를 읽기 쉬운 문자열로 바꾼다.

단위는 1024 기준이다 (1KB = 1024B).
"""
import re

UNIT = 1024

# 단위 글자 → 1024의 몇 제곱인지
_POWERS = {"": 0, "B": 0, "K": 1, "KB": 1, "M": 2, "MB": 2, "G": 3, "GB": 3, "T": 4, "TB": 4}
_PATTERN = re.compile(r"^(\d+(?:\.\d+)?)([A-Z]*)$")
_NAMES = ["B", "KB", "MB", "GB", "TB"]


def parse_size(text: str) -> int:
    """'5GB', '1.5 mb', '100' 같은 문자열을 바이트 수(양의 정수)로 바꾼다."""
    cleaned = text.replace(" ", "").upper()
    match = _PATTERN.match(cleaned)
    if not match or match.group(2) not in _POWERS:
        raise ValueError(f"용량 형식이 올바르지 않습니다: {text!r} (예: 5GB, 500MB)")
    number = float(match.group(1))
    result = int(number * UNIT ** _POWERS[match.group(2)])
    if result <= 0:
        raise ValueError(f"용량은 0보다 커야 합니다: {text!r}")
    return result


def format_size(n: int) -> str:
    """바이트 수를 B/KB/MB/GB/TB 단위 문자열로 바꾼다 (1KB 이상은 소수 한 자리)."""
    if n < UNIT:
        return f"{n} B"
    value = float(n)
    index = 0
    while value >= UNIT and index < len(_NAMES) - 1:
        value /= UNIT
        index += 1
    return f"{value:.1f} {_NAMES[index]}"
