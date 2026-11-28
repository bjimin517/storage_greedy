"""완전탐색: 2단계 후보의 모든 부분집합(2^n개)을 비트마스크로 확인해 최적 조합을 찾는다 (SPEC 3.9).

itertools를 쓰지 않고, mask의 i번째 비트가 1이면 i번째 후보를 고른 것으로 본다.
부분집합의 합은 '가장 낮은 1비트를 뺀 부분집합'의 합에 그 후보 하나를 더해 구한다 (각 mask를 O(1)에).
"""
import math

from storage_greedy.candidates import Candidate

MAX_FILES = 22  # 결정 16: 1회 약 1.2초·메모리 약 400MB (n=24는 5초 안이지만 약 1.5GB)


def _better(a: tuple[bool, float, int, int], b: tuple[bool, float, int, int]) -> bool:
    """(목표 확보, 손실, 초과량, 파일 수) a가 b보다 좋은지 (결정 27, 손실은 부동소수점 오차 허용)."""
    if a[0] != b[0]:
        return a[0]
    if not math.isclose(a[1], b[1], rel_tol=1e-9, abs_tol=1e-12):
        return a[1] < b[1]
    if a[2] != b[2]:
        return a[2] < b[2]
    return a[3] < b[3]


def exhaustive(stage2: list[Candidate], need: int, limit: int = MAX_FILES) -> list[Candidate]:
    """need 이상을 확보하는 조합 중 가장 좋은 것을 돌려준다(경로순). 후보가 limit개를 넘으면 ValueError."""
    n = len(stage2)
    if n > limit:
        raise ValueError(f"완전탐색은 후보 {limit}개까지만 합니다 (지금 {n}개)")
    if need <= 0 or n == 0:
        return []
    if sum(c.size for c in stage2) < need:
        # 전부 골라도 목표에 못 미치면 그리디처럼 고를 수 있는 후보를 모두 고른다 (목표 확보 불가)
        paths = {c.path for c in stage2}
        return sorted((c for c in stage2 if c.requires <= paths), key=lambda c: c.path)
    index = {c.path: i for i, c in enumerate(stage2)}
    # 순서 조건: (대표의 비트, 먼저 골라야 하는 후보들의 비트 묶음)
    rules = []
    for i, c in enumerate(stage2):
        if c.requires:
            req = 0
            for p in c.requires:
                if p not in index:  # 먼저 골라야 할 후보가 없으면 이 대표는 고를 수 없다
                    req = -1
                    break
                req |= 1 << index[p]
            rules.append((1 << i, req))

    total = 1 << n
    sizes = [0] * total
    losses = [0.0] * total
    counts = [0] * total
    best_mask, best_key = 0, (False, math.inf, 0, 0)
    for mask in range(1, total):
        low = mask & -mask                 # 가장 낮은 1비트
        i = low.bit_length() - 1
        prev = mask ^ low
        sizes[mask] = sizes[prev] + stage2[i].size
        losses[mask] = losses[prev] + stage2[i].loss
        counts[mask] = counts[prev] + 1
        if any(mask & bit and (req == -1 or mask & req != req) for bit, req in rules):
            continue
        reached = sizes[mask] >= need
        key = (reached, losses[mask], sizes[mask] - need if reached else 0, counts[mask])
        if _better(key, best_key):
            best_mask, best_key = mask, key
    return sorted((c for i, c in enumerate(stage2) if best_mask >> i & 1), key=lambda c: c.path)
