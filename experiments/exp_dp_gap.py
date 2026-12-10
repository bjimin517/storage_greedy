"""실험 5: 후보가 많을 때의 그리디-최적 격차 (결정 32). 보고용 수치다.

완전탐색은 후보 22개까지만 돌 수 있으므로, 파일 크기를 KB 단위(1KB~1MB)로 정해 용량 기준 DP로 최적 손실을 구한다.
크기가 모두 KB의 배수이면 KB 단위로 계산해도 반올림이 없어서 DP의 답이 정확한 최적이다.
후보 50·200·1,000개마다 문제 100개(고정 시드)를 만들어 세 전략과 '셋 중 최선'을 DP의 최적과 비교한다.
유사 사진 묶음(대표의 순서 조건)은 DP에 넣기 어려워 이 실험에서는 뺀다.
오차율 = (그리디 손실 − 최적 손실) / 최적 손실.
"""
import csv
import math
import os
import random
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage_greedy.candidates import Candidate  # noqa: E402
from storage_greedy.select import STRATEGIES, Selection, best, greedy  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
KB = 1024
SIZES = (50, 200, 1000)  # 후보 수
RUNS = 100  # 후보 수마다 문제 수
BEST = "셋 중 최선"
SCALE = 100  # 손실을 0.01 단위 정수로 바꿔 DP에서 부동소수점 오차를 없앤다


def dp_min_loss(cands: list[Candidate], need: int, unit: int = KB) -> float:
    """need 바이트 이상을 확보하는 조합의 최소 삭제 손실을 DP로 구한다. 확보할 수 없으면 inf.

    '지울 파일의 손실 합을 최소로' = '남길 파일의 손실 합을 최대로'이고, 남길 파일의 크기 합은
    (전체 − need) 이하여야 한다. 그래서 0/1 배낭 문제로 풀고, 전체 손실에서 남길 손실을 뺀다.
    best[w] = 크기 합이 w(unit 단위) 이하인 '남길 파일' 조합의 최대 손실 합. 표는 한 줄만 둔다.
    """
    if need <= 0:
        return 0.0
    for c in cands:
        if c.size % unit:
            raise ValueError(f"{c.path}의 크기 {c.size}가 {unit}의 배수가 아닙니다")
    total = sum(c.size for c in cands)
    if total < need:
        return math.inf
    cap = (total - need) // unit  # 크기가 unit의 배수이므로 내림해도 답이 그대로다
    values = [round(c.loss * SCALE) for c in cands]
    best_keep = [0] * (cap + 1)
    for c, v in zip(cands, values):
        s = c.size // unit
        if s > cap:
            continue  # 이 파일은 남길 수 없다(반드시 지워야 한다)
        # 파일 하나씩 넣으며 표를 갱신한다: w칸은 '안 남김'(그대로)과 '남김'(w−s칸 + v) 중 큰 값
        shifted = [a if a >= b + v else b + v for a, b in zip(best_keep[s:], best_keep)]
        best_keep = best_keep[:s] + shifted
    return (sum(values) - best_keep[cap]) / SCALE


def make(rng: random.Random, n: int) -> tuple[list[Candidate], int]:
    """후보 n개(크기 1KB~1MB, KB 단위 정수; 중요도 10~100)와 목표(전체 크기의 10~90%)."""
    cands = []
    for i in range(n):
        importance = round(rng.uniform(10, 100), 2)
        cands.append(Candidate(f"f{i}", rng.randint(1, 1024) * KB, importance, importance))
    total = sum(c.size for c in cands)
    return cands, int(total * rng.uniform(0.1, 0.9))


def run_case(cands: list[Candidate], need: int) -> list[dict]:
    """한 문제에서 세 전략과 셋 중 최선을 DP의 최적과 비교한 줄들을 돌려준다."""
    t0 = time.perf_counter()
    opt = dp_min_loss(cands, need)
    dp_sec = time.perf_counter() - t0
    sels = []
    for name, key in STRATEGIES.items():
        t0 = time.perf_counter()
        sel = Selection(name, greedy(cands, need, key), need)
        sels.append((sel, time.perf_counter() - t0))
    rows = [{"전략": s.name, "손실": round(s.loss, 2), "파일 수": s.count, "초": sec} for s, sec in sels]
    top = best([s for s, _ in sels])
    rows.append({"전략": BEST, "손실": round(top.loss, 2), "파일 수": top.count, "초": sum(sec for _, sec in sels)})
    for r in rows:
        r.update({"후보 수": len(cands), "목표(KB)": round(need / KB, 1), "최적 손실": opt, "DP 초": dp_sec})
    return rows


def _gap(r: dict) -> float:
    """한 줄의 오차율."""
    return (r["손실"] - r["최적 손실"]) / r["최적 손실"]


def summarize(rows: list[dict]) -> dict:
    """후보 수·전략별 오차율 중앙값·최댓값과 최적과 손실이 같은 문제 수."""
    out: dict = {}
    for r in rows:
        out.setdefault(r["후보 수"], {}).setdefault(r["전략"], []).append(r)
    for n, by in out.items():
        for name, rs in by.items():
            gaps = [_gap(r) for r in rs if r["최적 손실"] > 0]
            by[name] = {"문제 수": len(rs), "중앙값": statistics.median(gaps), "최댓값": max(gaps),
                        "최적과 같음": sum(1 for r in rs if math.isclose(r["손실"], r["최적 손실"], abs_tol=1e-6))}
    return out


def main() -> None:
    """실험을 실행하고 CSV와 요약을 남긴다."""
    rng = random.Random(2026)
    rows = []
    for n in SIZES:
        for run in range(RUNS):
            for r in run_case(*make(rng, n)):
                rows.append({"실행": run, **r})
        print(f"후보 {n}개 완료", flush=True)
    os.makedirs(RESULTS, exist_ok=True)
    cols = ["후보 수", "실행", "목표(KB)", "전략", "최적 손실", "손실", "파일 수", "초", "DP 초"]
    with open(os.path.join(RESULTS, "dp_gap.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({**r, "초": f"{r['초']:.6f}", "DP 초": f"{r['DP 초']:.3f}"})
    for n, by in summarize(rows).items():
        dp = statistics.median(r["DP 초"] for r in rows if r["후보 수"] == n and r["전략"] == BEST)
        g = statistics.median(r["초"] for r in rows if r["후보 수"] == n and r["전략"] == BEST)
        print(f"[후보 {n}개, 문제 {RUNS}개] DP 중앙값 {dp:.2f}초, 그리디 셋 합계 중앙값 {g * 1000:.2f}ms")
        for name, s in by.items():
            print(f"  {name:<12} 중앙값 {s['중앙값']:7.2%}  최댓값 {s['최댓값']:7.2%}  최적과 같음 {s['최적과 같음']}/{s['문제 수']}")


if __name__ == "__main__":
    main()
