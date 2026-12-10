"""실험 6: 단순 규칙('오래된 파일부터 지우기')과 그리디 추천 결과 비교 (결정 33). 평가 기준이 아니라 보고용 수치다.

발표 피드백("단순 규칙 기반 방식과 비교해 그리디 선택의 근거를 보여 달라")에 답하려고 만들었다.
네 상황 실험(exp_scenarios.py)과 같은 시드·같은 순서로 같은 가짜 폴더 400개와 목표를 다시 만들고,
같은 2단계 후보·부족분에서 다음을 비교한다.
- 오래된 순: 수정·열람 시각 중 최근 값이 가장 오래된 파일부터 고른다. 중요도를 보지 않는 단순 규칙이다.
- 큰 파일 순: 크기만 보는 단순 규칙 (세 전략 중 하나).
- 추천: 세 전략 중 가장 좋은 결과 (프로그램이 실제로 보여 주는 것).
- 최적: 완전탐색.
주의: 삭제 손실의 30%가 최근성 점수라서, 오래된 순은 손실 기준에서 일부 유리한 출발을 한다.

사용: python experiments/exp_simple_rule.py <비어 있는 작업 폴더>
가짜 폴더는 작업 폴더 안에만 만들고 지우지 않는다.
"""
import csv
import math
import os
import random
import statistics
import sys
import time
from typing import Iterator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.exp_scenarios import RUNS, SCENARIOS, SEED, check_work_folder  # noqa: E402
from storage_greedy.candidates import Candidate  # noqa: E402
from storage_greedy.exhaustive import exhaustive  # noqa: E402
from storage_greedy.pipeline import Prepared, prepare  # noqa: E402
from storage_greedy.select import best, greedy, run_strategies, select_stage1  # noqa: E402
from tests.builder import NOW, Spec, build  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
KB = 1024
METHODS = ["오래된 순", "큰 파일 순", "추천"]


def problems(rng: random.Random, runs: int = RUNS) -> Iterator[tuple[str, int, list[Spec], float]]:
    """(상황, 실행 번호, 파일 목록, 목표 비율)을 네 상황 실험과 같은 순서로 만든다."""
    for name, make in SCENARIOS.items():
        for run in range(runs):
            specs = make(rng)
            yield name, run, specs, rng.uniform(0.1, 0.9)


def oldest_first(p: Prepared, need: int) -> list[Candidate]:
    """단순 규칙: 2단계 후보를 '수정·열람 시각 중 최근 값'이 오래된 순으로 고른다 (같으면 경로순)."""
    def last_used(c: Candidate) -> tuple:
        info = p.files.get(c.path)
        return (max(info.mtime, info.atime), c.path)
    return greedy(p.stage2, need, last_used)


def run_case(root: str, ratio: float) -> dict:
    """가짜 폴더 하나에서 오래된 순·큰 파일 순·추천·최적의 2단계 손실을 구한다. 목표는 후보 전체 크기 × ratio."""
    p = prepare(root, [], now=NOW)
    target = round(sum(c.size for c in p.stage1 + p.stage2) * ratio)
    need = target - sum(c.size for c in select_stage1(p.stage1, target))

    start = time.perf_counter()
    rule = oldest_first(p, need)
    rule_time = time.perf_counter() - start
    start = time.perf_counter()
    selections = run_strategies(p.stage1, p.stage2, target)
    recommended = best(selections)
    greedy_time = time.perf_counter() - start
    start = time.perf_counter()
    optimum = sum(c.loss for c in exhaustive(p.stage2, need))  # 1단계 손실은 항상 0
    exhaustive_time = time.perf_counter() - start

    largest = next(s for s in selections if s.name == "큰 파일 순")
    return {"2단계 후보": len(p.stage2), "목표": target, "부족분": need,
            "오래된 순 손실": round(sum(c.loss for c in rule), 4), "오래된 순 파일 수": len(rule),
            "큰 파일 순 손실": round(largest.loss, 4),
            "추천 손실": round(recommended.loss, 4), "추천 전략": recommended.name, "추천 파일 수": recommended.count,
            "최적 손실": round(optimum, 4),
            "오래된 순 초": round(rule_time, 6), "추천 초": round(greedy_time, 6),
            "완전탐색 초": round(exhaustive_time, 6)}


def _same(a: float, b: float) -> bool:
    """반올림 오차만 같은 값으로 본다."""
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)


def _describe(rows: list[dict], method: str) -> dict:
    """한 방법의 손실 중앙값과 최적 대비 오차율. 최적 손실이 0인 줄은 오차율에서 뺀다 (결정 19)."""
    loss = f"{method} 손실"
    gaps = [(r[loss] - r["최적 손실"]) / r["최적 손실"] for r in rows if r["최적 손실"] > 0]
    return {
        "손실 중앙값": statistics.median(r[loss] for r in rows),
        "오차율 중앙값": statistics.median(gaps) if gaps else None,
        "오차율 최댓값": max(gaps) if gaps else None,
        "최적과 같은 비율": sum(abs(g) < 1e-6 for g in gaps) / len(gaps) if gaps else None,
    }


def _group(rows: list[dict]) -> dict:
    """결과 줄 묶음 하나의 요약: 승패 횟수, 방법별 오차율, 시간 중앙값."""
    return {
        "횟수": len(rows),
        "최적 손실 0": sum(r["최적 손실"] == 0 for r in rows),
        "추천이 나음": sum(r["추천 손실"] < r["오래된 순 손실"] and not _same(r["추천 손실"], r["오래된 순 손실"])
                       for r in rows),
        "같음": sum(_same(r["추천 손실"], r["오래된 순 손실"]) for r in rows),
        "오래된 순이 나음": sum(r["오래된 순 손실"] < r["추천 손실"] and not _same(r["추천 손실"], r["오래된 순 손실"])
                          for r in rows),
        **{m: _describe(rows, m) for m in METHODS},
        "오래된 순 초 중앙값": statistics.median(r["오래된 순 초"] for r in rows),
        "추천 초 중앙값": statistics.median(r["추천 초"] for r in rows),
        "완전탐색 초 중앙값": statistics.median(r["완전탐색 초"] for r in rows),
    }


def summarize(rows: list[dict]) -> dict[str, dict]:
    """상황별 요약과 네 상황을 합친 '전체' 요약."""
    summary = {name: _group([r for r in rows if r["상황"] == name]) for name in dict.fromkeys(r["상황"] for r in rows)}
    summary["전체"] = _group(rows)
    return summary


def _percent(value: float | None) -> str:
    """비율을 %로 (값이 없으면 '없음')."""
    return "없음" if value is None else f"{value:.1%}"


def main() -> None:
    """네 상황을 100회씩 실행해 CSV로 저장하고 요약을 출력한다."""
    if len(sys.argv) != 2:
        sys.exit("사용: python experiments/exp_simple_rule.py <비어 있는 작업 폴더>")
    work = os.path.abspath(sys.argv[1])
    try:
        check_work_folder(work)
    except ValueError as error:
        sys.exit(str(error))

    numbers = {name: i for i, name in enumerate(SCENARIOS, 1)}
    rows = []
    for name, run, specs, ratio in problems(random.Random(SEED)):
        root = os.path.join(work, f"s{numbers[name]}", f"r{run:03d}")
        os.makedirs(root)
        build(root, specs)
        rows.append({"상황": name, "실행": run, **run_case(root, ratio)})

    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "simple_rule.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for name, s in summarize(rows).items():
        print(f"\n[{name}] {s['횟수']}회, 최적 손실 0 {s['최적 손실 0']}회 | 추천이 나음 {s['추천이 나음']}, "
              f"같음 {s['같음']}, 오래된 순이 나음 {s['오래된 순이 나음']} | 오래된 순 {s['오래된 순 초 중앙값'] * 1000:.3f}ms, "
              f"추천 {s['추천 초 중앙값'] * 1000:.3f}ms, 완전탐색 {s['완전탐색 초 중앙값'] * 1000:.1f}ms")
        for m in METHODS:
            d = s[m]
            print(f"  {m}: 손실 중앙값 {d['손실 중앙값']:.1f}, 오차율 중앙값 {_percent(d['오차율 중앙값'])}, "
                  f"최대 {_percent(d['오차율 최댓값'])}, 최적과 같음 {_percent(d['최적과 같은 비율'])}")


if __name__ == "__main__":
    main()
