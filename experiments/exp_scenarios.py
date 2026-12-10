"""실험 4: 네 상황에서 세 그리디 전략과 완전탐색 비교 (결정 31). 평가 기준이 아니라 보고용 수치다.

상황마다 가짜 폴더를 100개씩(고정 시드) 만들어 실제 프로그램과 같은 과정(스캔 → 중요도 → 중복 탐지 →
1단계 → 2단계)을 돌린다. 완전탐색은 세 전략과 같은 2단계 후보와 부족분으로 최적 손실을 구한다.
상황별 조건은 결과를 보기 전에 정했고, 결과를 본 뒤에 바꾸지 않았다.

사용: python experiments/exp_scenarios.py <비어 있는 작업 폴더>
가짜 폴더는 작업 폴더 안에만 만들고 지우지 않는다. 유사 사진은 실험 3에서 다루므로 사진은 넣지 않는다.
"""
import csv
import os
import random
import statistics
import sys
import time
from typing import Callable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage_greedy.exhaustive import exhaustive  # noqa: E402
from storage_greedy.pipeline import prepare  # noqa: E402
from storage_greedy.select import STRATEGIES, best, run_strategies, select_stage1  # noqa: E402
from tests.builder import NOW, Spec, build  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
RUNS = 100
SEED = 2026
KB = 1024


def _spec(rng: random.Random, rel: str, kb: tuple[int, int], days: tuple[int, int]) -> Spec:
    """크기(KB 범위)와 경과 일수(범위)를 무작위로 정한 파일. 0.5일을 더해 최근성 경계를 피한다."""
    return Spec(rel, size=rng.randint(kb[0] * KB, kb[1] * KB), mtime_days=rng.randint(*days) + 0.5)


def important_large(rng: random.Random) -> list[Spec]:
    """최근에 쓴 큰 문서·영상 3~4개와, 오래된 작은 설치·압축·기타 파일 9~12개."""
    large = [_spec(rng, f"Documents/중요{i}{rng.choice(['.pdf', '.docx', '.pptx', '.mp4'])}", (20, 60), (1, 29))
             for i in range(rng.randint(3, 4))]
    rest = [_spec(rng, f"Downloads/일반{i}{rng.choice(['.dmg', '.exe', '.zip', '.iso'])}", (2, 20), (181, 700))
            for i in range(rng.randint(9, 12))]
    return large + rest


def low_small(rng: random.Random) -> list[Spec]:
    """오래된 작은 임시·로그 파일 9~12개와, 중간 중요도의 큰 음악·압축 파일 3~4개."""
    low = [_spec(rng, f"Downloads/임시{i}{rng.choice(['.tmp', '.log', '.cache'])}", (1, 4), (181, 700))
           for i in range(rng.randint(9, 12))]
    rest = [_spec(rng, f"Music/보통{i}{rng.choice(['.mp3', '.flac', '.zip', '.rar'])}", (20, 40), (31, 180))
            for i in range(rng.randint(3, 4))]
    return low + rest


def many_duplicates(rng: random.Random) -> list[Spec]:
    """중복 묶음 4~6개(묶음마다 원본 1개와 사본 1~3개)와 일반 파일 8~10개."""
    specs = []
    for g in range(rng.randint(4, 6)):
        size = rng.randint(5 * KB, 40 * KB)
        seed = f"중복 묶음 {g}|".encode("utf-8")
        content = (seed * (size // len(seed) + 1))[:size]
        ext = rng.choice([".pdf", ".mp4", ".zip", ".hwp"])
        folders = ["Documents", "Downloads", "Desktop", "Projects"][:1 + rng.randint(1, 3)]
        specs += [Spec(f"{folder}/묶음{g}{ext}", content=content, mtime_days=rng.randint(1, 700) + 0.5)
                  for folder in folders]
    specs += [_mixed_file(rng, f"일반{i}") for i in range(rng.randint(8, 10))]
    return specs


def _mixed_file(rng: random.Random, name: str) -> Spec:
    """종류·위치·크기·날짜를 모두 무작위로 정한 파일."""
    folder = rng.choice(["Documents", "Movies", "Desktop", "Downloads", "Projects", "temp"])
    ext = rng.choice([".pdf", ".hwp", ".mp4", ".py", ".mp3", ".zip", ".dmg", ".log", ".dat"])
    return _spec(rng, f"{folder}/{name}{ext}", (1, 60), (0, 700))


def mixed(rng: random.Random) -> list[Spec]:
    """여러 종류가 섞인 파일 12~16개."""
    return [_mixed_file(rng, f"파일{i}") for i in range(rng.randint(12, 16))]


SCENARIOS: dict[str, Callable[[random.Random], list[Spec]]] = {
    "중요한 대용량 파일": important_large,
    "저중요도 소형 파일": low_small,
    "중복 사본이 많은 폴더": many_duplicates,
    "여러 종류가 섞인 폴더": mixed,
}


def check_work_folder(path: str) -> None:
    """작업 폴더를 준비한다. 이미 내용이 있으면 덮어쓰지 않도록 멈춘다."""
    os.makedirs(path, exist_ok=True)
    if os.listdir(path):
        raise ValueError(f"작업 폴더가 비어 있지 않습니다: {path}")


def run_case(root: str, ratio: float) -> list[dict]:
    """가짜 폴더 하나에서 세 전략과 완전탐색을 비교한다. 목표는 후보 전체 크기 × ratio."""
    p = prepare(root, [], now=NOW)
    target = round(sum(c.size for c in p.stage1 + p.stage2) * ratio)
    need = target - sum(c.size for c in select_stage1(p.stage1, target))

    start = time.perf_counter()
    selections = run_strategies(p.stage1, p.stage2, target)
    greedy_time = time.perf_counter() - start
    start = time.perf_counter()
    optimum = sum(c.loss for c in exhaustive(p.stage2, need))  # 1단계 손실은 항상 0
    exhaustive_time = time.perf_counter() - start

    recommended = best(selections).name
    return [{"1단계 후보": len(p.stage1), "2단계 후보": len(p.stage2), "목표": target, "부족분": need,
             "전략": s.name, "손실": round(s.loss, 4), "최적 손실": round(optimum, 4), "파일 수": s.count,
             "확보": s.secured, "초과": s.excess, "추천": recommended,
             "그리디 초": round(greedy_time, 6), "완전탐색 초": round(exhaustive_time, 6)} for s in selections]


def _describe(rows: list[dict]) -> dict:
    """결과 줄들의 손실·파일 수·초과량·오차율 요약. 최적 손실이 0인 줄은 오차율에서 뺀다 (결정 19)."""
    gaps = [(r["손실"] - r["최적 손실"]) / r["최적 손실"] for r in rows if r["최적 손실"] > 0]
    return {
        "손실 중앙값": statistics.median(r["손실"] for r in rows),
        "파일 수 중앙값": statistics.median(r["파일 수"] for r in rows),
        "초과 중앙값": statistics.median(r["초과"] for r in rows),
        "오차율 중앙값": statistics.median(gaps) if gaps else None,
        "오차율 최댓값": max(gaps) if gaps else None,
        "최적과 같은 비율": sum(abs(g) < 1e-6 for g in gaps) / len(gaps) if gaps else None,
    }


def summarize(rows: list[dict]) -> dict[str, dict]:
    """상황별로 전략 세 개와 추천 결과(세 전략 중 가장 좋은 것)를 요약한다."""
    summary = {}
    for name in dict.fromkeys(r["상황"] for r in rows):
        mine = [r for r in rows if r["상황"] == name]
        runs = {r["실행"]: r for r in mine}  # 실행마다 한 줄 (전략과 상관없는 값용)
        summary[name] = {
            "횟수": len(runs),
            "최적 손실 0": sum(r["최적 손실"] == 0 for r in runs.values()),
            "1단계만으로 달성": sum(r["부족분"] <= 0 for r in runs.values()),
            "그리디 초 중앙값": statistics.median(r["그리디 초"] for r in runs.values()),
            "완전탐색 초 중앙값": statistics.median(r["완전탐색 초"] for r in runs.values()),
            "추천 결과": _describe([r for r in mine if r["전략"] == r["추천"]]),
            "전략": {s: _describe([r for r in mine if r["전략"] == s])
                   for s in STRATEGIES if any(r["전략"] == s for r in mine)},
        }
    return summary


def _percent(value: float | None) -> str:
    """비율을 %로 (값이 없으면 '없음')."""
    return "없음" if value is None else f"{value:.1%}"


def main() -> None:
    """네 상황을 100회씩 실행해 CSV로 저장하고 요약을 출력한다."""
    if len(sys.argv) != 2:
        sys.exit("사용: python experiments/exp_scenarios.py <비어 있는 작업 폴더>")
    work = os.path.abspath(sys.argv[1])
    try:
        check_work_folder(work)
    except ValueError as error:
        sys.exit(str(error))

    rng = random.Random(SEED)
    rows = []
    for number, (name, make) in enumerate(SCENARIOS.items(), 1):
        for run in range(RUNS):
            root = os.path.join(work, f"s{number}", f"r{run:03d}")
            os.makedirs(root)
            build(root, make(rng))
            rows += [{"상황": name, "실행": run, **row} for row in run_case(root, rng.uniform(0.1, 0.9))]

    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "scenarios.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for name, s in summarize(rows).items():
        print(f"\n[{name}] {s['횟수']}회, 1단계만으로 달성 {s['1단계만으로 달성']}회, 최적 손실 0 {s['최적 손실 0']}회, "
              f"그리디 {s['그리디 초 중앙값'] * 1000:.3f}ms, 완전탐색 {s['완전탐색 초 중앙값'] * 1000:.1f}ms")
        for label, d in [*s["전략"].items(), ("추천 결과", s["추천 결과"])]:
            print(f"  {label}: 손실 {d['손실 중앙값']:.1f}, 파일 {d['파일 수 중앙값']:g}개, 초과 {d['초과 중앙값'] / KB:.1f}KB, "
                  f"오차율 중앙값 {_percent(d['오차율 중앙값'])}, 최대 {_percent(d['오차율 최댓값'])}, "
                  f"최적과 같음 {_percent(d['최적과 같은 비율'])}")


if __name__ == "__main__":
    main()
