# 시각화 페이지 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 설치 없이 HTML 파일 하나를 열면, 지울 용량을 0MB부터 입력해 어떤 파일이 왜 지워지고 남는지 보는 탐색 모드와 7단계 발표 모드가 동작하게 한다. 계산은 브라우저 안의 파이썬(Pyodide)이 기존 `storage_greedy` 코드로 한다.

**Architecture:** 파이썬 쪽은 분석을 `prepare`(스캔~후보, 용량 무관)와 `explain`(용량별 선택·평가 → 화면용 JSON)으로 나누고, 데모 폴더 생성기(`demo.py`)와 브라우저용 진입점(`webapp.py`)을 더한다. `tools/build_app.py`가 패키지 소스를 `app/template.html`에 넣어 `app/storage_greedy_app.html`을 만든다. 화면 JS는 JSON을 그리기만 한다.

**Tech Stack:** Python 3.14 (`.venv`), Pillow, pytest; 브라우저 쪽은 순수 HTML/CSS/JS + Pyodide v314.0.8(jsDelivr CDN, 버전 고정).

**Spec:** `docs/superpowers/specs/2026-11-28-visualizer-design.md` (승인됨), `SPEC.md`

## Global Constraints

- 파일 삭제·이동 코드 금지 (CLAUDE.md). 화면에도 삭제 실행 버튼 없음.
- 선택·평가 알고리즘을 JS로 다시 구현하지 않는다. JS는 `webapp.run()`이 준 JSON을 그리기만 한다 (설계 반목표).
- 트리 작업은 재귀 금지·스택 사용 (결정 1, 21). 외부 라이브러리는 Pillow만, Pyodide는 실행 환경 (결정 30으로 기록).
- 기존 테스트(81개)와 CLI 동작(`main.py`, `analyze()`)은 그대로 유지.
- 한국어 docstring·주석·화면 문구. 사용자 문자열(파일 이름)은 화면에 넣을 때 `textContent`로만 넣는다(`innerHTML`에 넣지 않음).
- Pyodide URL: `https://cdn.jsdelivr.net/pyodide/v314.0.8/full/`. 메인 스레드에서 실행(웹 워커 없음, `file://`로 열어도 동작).
- 완전탐색: 2단계 후보 ≤ 16이면 자동, 17~22면 버튼으로만, > 22면 "후보가 많아 생략". 상한 22(`exhaustive.MAX_FILES`)는 그대로.
- 폴더 불러오기 제한: 합계 200MB 또는 파일 2,000개 초과면 거부.
- 실행: `.venv/bin/python -m pytest -q`. 작업마다 커밋(main 브랜치, 이전 작업과 같은 방식). push는 마지막에 사용자 확인 후.

## Review Focus

1. **목표 용량 0과 전체보다 큰 값**: 0이면 아무것도 지우지 않고 모든 파일이 "남김"이어야 한다. 전체보다 크면 "목표 확보 불가"가 보여야 한다 (작업 5 테스트).
2. **잘못된 용량 입력**(빈칸, 음수, 문자): 마지막 결과를 유지하고 입력칸 아래에 안내를 띄운다. 파이썬은 호출하지 않는다 (작업 7 브라우저 확인).
3. **특수문자·한글·공백이 든 파일 이름**(`<b>&"x".txt` 같은 이름): 화면이 깨지거나 HTML로 해석되면 안 된다 → 데모에 이런 이름의 파일을 넣고 확인한다 (작업 4 테스트, 작업 7 브라우저 확인).
4. **불러온 폴더가 비었거나 너무 큼**: 빈 폴더는 "분석할 파일이 없습니다", 제한 초과는 거부 안내를 띄우고 이전 데모 상태를 유지한다 (작업 6 테스트, 작업 9 확인).
5. **보호 토글 뒤 재계산**: 보호한 파일은 즉시 어떤 전략에서도 삭제 추천에서 빠져야 하고, 해제하면 돌아와야 한다 (작업 6 테스트).

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `storage_greedy/scan.py` (수정) | 제외 항목 기록 `ScanResult.excluded` |
| `storage_greedy/duplicates.py` (수정) | 경로→내용 해시 `DupResult.hashes`, 검사 중 변경 시뮬레이션 훅 |
| `storage_greedy/similar.py` (수정) | 경로→dHash `SimilarResult.hashes` |
| `storage_greedy/pipeline.py` (수정) | `Prepared`, `prepare()`, `analyze()`는 prepare를 사용 |
| `storage_greedy/demo.py` (새) | 모든 경우가 든 데모 폴더 생성 |
| `storage_greedy/explain.py` (새) | `explain(prepared, target, run_exhaustive)` → 화면용 dict |
| `storage_greedy/webapp.py` (새) | 브라우저에서 부르는 상태 보관 진입점 (JSON 문자열 반환) |
| `app/template.html` (새) | 화면 HTML/CSS/JS, `/*PY_SOURCES*/` 자리표시 |
| `tools/build_app.py` (새) | 템플릿 + 패키지 소스 → `app/storage_greedy_app.html` |
| `README.md` (새) | 열어 보는 법(Windows 포함), CLI 사용법 |

---

### Task 1: 제외 항목 기록

**Files:** Modify `storage_greedy/scan.py`; Test `tests/test_scan.py`

**Interfaces:**
- Produces: `@dataclass ExcludedEntry(path: str, parent: str, is_dir: bool)`, `ScanResult.excluded: list[ExcludedEntry]` (스캔 순서대로)

- [ ] **Step 1: 실패하는 테스트**

```python
def test_excluded_entries_recorded(tmp_path):
    build(tmp_path, [Spec("a.txt", size=1), Spec(".hidden/x.txt", size=1), Spec("sub/.DS_Store", size=1)])
    r = scan(str(tmp_path), [])
    got = sorted((os.path.relpath(e.path, tmp_path), os.path.relpath(e.parent, tmp_path), e.is_dir) for e in r.excluded)
    assert got == [(".hidden", ".", True), ("sub/.DS_Store", "sub", False)]
    assert r.root.size == 1   # 크기에는 여전히 넣지 않음
```

- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m pytest tests/test_scan.py -q` → FAIL
- [ ] **Step 3: 구현** — `is_excluded(entry.name)`로 건너뛸 때 `ExcludedEntry(entry.path, folder.path, entry.is_dir(follow_symlinks=False))`를 기록. stat은 하지 않는다.
- [ ] **Step 4: 통과 확인** — 전체 `pytest -q` PASS
- [ ] **Step 5: 커밋** — `feat: 스캔에서 분석 제외 항목 기록`

---

### Task 2: 해시값 보관과 검사 중 변경 시뮬레이션

**Files:** Modify `storage_greedy/duplicates.py`, `storage_greedy/similar.py`; Test `tests/test_duplicates.py`, `tests/test_similar.py`

**Interfaces:**
- Produces: `DupResult.hashes: dict[str, str]` (해시를 계산한 모든 파일 경로 → SHA-256 16진수), `find_duplicates(files, imp, simulate_change: frozenset[str] = frozenset()) -> DupResult`, `SimilarResult.hashes: dict[str, int]` (지문을 만든 사진 → dHash)

- [ ] **Step 1: 실패하는 테스트**

```python
def test_hashes_kept(tmp_path):
    _, d = run(tmp_path, [Spec("a", b"q" * 10), Spec("b", b"q" * 10)])
    assert len({h for h in d.hashes.values()}) == 1 and len(d.hashes) == 2

def test_simulated_change_is_detected_for_real(tmp_path):
    build(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    r = scan(str(tmp_path), [])
    d = find_duplicates(r.files, lambda p: 50.0, simulate_change=frozenset({str(tmp_path / "b")}))
    assert [(os.path.basename(c.path), c.what) for c in d.changed] == [("b", "크기, 수정 시각")]
```
```python
# tests/test_similar.py
def test_similar_hashes_kept(tmp_path):
    gradient(tmp_path / "g.png")
    res = find_similar(scan(str(tmp_path), []).files, lambda p: 50.0, exclude=set())
    assert list(res.hashes.values()) == [0]
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현** — `simulate_change`에 든 경로는 `fileio.checked`에 넘기는 함수를 "파일 끝에 b'\\0' 1바이트를 덧붙인 뒤 `fileio.sha256_file` 호출"로 감싼다(검사 직전·직후 비교는 기존 `checked` 그대로). 덧붙인 직후 `os.utime`으로 수정 시각을 1초 뒤로 옮겨 "크기, 수정 시각"이 모두 바뀌게 한다. 성공한 해시는 `hashes`에 기록. `find_similar`는 계산한 dHash를 `hashes`에 담는다.
- [ ] **Step 4: 통과 확인** — 전체 PASS
- [ ] **Step 5: 커밋** — `feat: 해시값 보관과 검사 중 변경 시뮬레이션 훅`

---

### Task 3: prepare / analyze 분리

**Files:** Modify `storage_greedy/pipeline.py`; Test `tests/test_pipeline.py`

**Interfaces:**
- Produces: `@dataclass Prepared(root: str, tree: Node, files: FileTable, imp: dict[str, Importance], dup: DupResult, sim: SimilarResult, stage1: list[Candidate], stage2: list[Candidate], mode: str, T: int, protect: list[str], issues: list[ScanIssue], changed: list[Changed], unreadable: set[str], excluded: list[ExcludedEntry], warnings: list[str], simulated: set[str])`, `prepare(root: str, protect: list[str], mode: str = "auto", T: int = DEFAULT_T, now: float | None = None, simulate_change: tuple[str, ...] = ()) -> Prepared`. `analyze()` 시그니처·결과 그대로(내부에서 `prepare` + `run_strategies`).

- [ ] **Step 1: 실패하는 테스트**

```python
def test_prepare_reused_for_two_targets(tmp_path):
    build(tmp_path, [Spec("a.tmp", size=3000), Spec("b.tmp", size=1000)])
    p = prepare(str(tmp_path), [], now=NOW)
    assert [run_strategies(p.stage1, p.stage2, t)[0].count for t in (500, 3500)] == [1, 2]
    assert analyze(str(tmp_path), 3500, [], now=NOW).best.count == 2

def test_prepare_marks_simulated(tmp_path):
    build(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    p = prepare(str(tmp_path), [], now=NOW, simulate_change=(str(tmp_path / "b"),))
    assert p.simulated == {os.path.realpath(tmp_path / "b")} and len(p.changed) == 1
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현** — 현재 `analyze` 본문의 선택 전까지를 `prepare`로 옮긴다. `simulate_change` 경로는 `os.path.realpath`로 맞춰 `find_duplicates`에 넘긴다. `unreadable`도 Prepared에 담는다. `analyze`는 `prepare` 후 `run_strategies`/`best`로 기존 `Analysis`를 만든다.
- [ ] **Step 4: 통과 확인** — 전체 PASS (기존 analyze 테스트 포함)
- [ ] **Step 5: 커밋** — `refactor: 분석을 prepare와 선택으로 분리`

---

### Task 4: 데모 폴더

**Files:** Create `storage_greedy/demo.py`, `tests/test_demo.py`

**Interfaces:**
- Produces: `@dataclass DemoInfo(root: str, protect: list[str], simulate_change: list[str])`, `make_demo(root: str, now: float) -> DemoInfo`, `DEMO_TARGET_HINT = 2 * 1024**2`

- [ ] **Step 1: 실패하는 테스트**

```python
def test_demo_covers_every_case(tmp_path):
    info = make_demo(str(tmp_path / "demo"), NOW)
    p = prepare(info.root, info.protect, now=NOW, simulate_change=tuple(info.simulate_change))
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
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현** — 기존 `tests/builder.py`와 같은 방식(내용·크기·`os.utime`으로 경과 일수)으로 `root` 아래에 만든다. 넣을 것: Documents/보고서.pdf와 Downloads/보고서.pdf(같은 내용), Downloads/setup.dmg(오래됨), Downloads/old.zip, Documents/중요/계약서.docx(보호 → `protect`에 그 폴더), Pictures/사진.png와 Downloads/사진_작게.png(Pillow로 그린 같은 그림의 원본·축소본, Pillow 없으면 생략), `.cache/thumb.tmp`, `.hidden/secret.txt`, `.DS_Store`, `empty.txt`(0바이트), `Desktop/<b>&"메모".txt`, `Downloads/잠김.bin`(마지막에 `os.chmod(…, 0)`), `Downloads/작업중.log`와 같은 내용·크기의 `Desktop/작업중.log`(뒤쪽 경로를 `simulate_change`에). 2단계 후보 ≤ 16. docstring에 "가상 폴더나 테스트 폴더에만 쓴다"고 적는다.
- [ ] **Step 4: 통과 확인** — PASS. 테스트 끝에 `tmp_path` 정리가 되도록 잠긴 파일 권한을 픽스처 정리에서 0o644로 되돌린다.
- [ ] **Step 5: 커밋** — `feat: 모든 경우가 든 데모 폴더 생성기`

---

### Task 5: explain — 화면용 JSON

**Files:** Create `storage_greedy/explain.py`, `tests/test_explain.py`

**Interfaces:**
- Consumes: `Prepared`, `run_strategies`, `best`, `exhaustive`, `treemap_rects`, `to_flat`, `reasons_text`의 규칙
- Produces: `AUTO_EXHAUSTIVE = 16`, `explain(p: Prepared, target: int, run_exhaustive: bool | None = None) -> dict`. dict 키(모두 JSON 직렬화 가능, 경로는 루트 기준 상대 경로 `rel`도 함께):
  - `target, mode, T, root_name, total_size, note, warnings`
  - `files`: `[{path, rel, name, size, category, status, stage, reasons, kept_rel, importance: {total, t, r, l, wt, wr, wl}, loss, protected, dup_group, similar_group, simulated}]` — `status` ∈ `"삭제 추천" | "남김" | "보호" | "검사 중 변경" | "읽기 실패"`(추천 전략 기준), `stage` ∈ `1 | 2 | None`, `wt/wr/wl` = 가중 기여도
  - `tree`: `to_flat` 행 + 제외 항목 행(`{path, parent, name, is_dir, excluded: true}`)
  - `treemap`: `[{path, x, y, w, h, is_dir}]` (960×480)
  - `dup`: `{size_groups: [{size, rels}], groups: [{hash8, rels, kept_rel}]}` (크기 묶음은 2개 이상만)
  - `similar`: `{groups: [{rep_rel, members: [{rel, distance}], bits: {rel: "64자리 0/1"}}], T}`
  - `stage1`: `{order: [rel], secured}`, `need`: 2단계 부족분(0 이상)
  - `strategies`: `[{name, stage2_order: [rel], secured, loss, excess, count, reached}]`, `best`: 추천 전략 이름
  - `exhaustive`: `{status: "done" | "button" | "skipped", n, rels?, loss?, secured?, excess?, count?, reached?, same_as_best?}`
  - `issues: [{rel, reason}]`, `changed: [{rel, what, simulated}]`

- [ ] **Step 1: 실패하는 테스트** (데모 폴더 기반, 픽스처로 `prepare` 1회)

`tests/conftest.py`에 픽스처 추가: `demo_prepared`(scope="module") — `tmp_path_factory`로 폴더를 만들고 `make_demo` → `prepare(info.root, info.protect, now=NOW, simulate_change=tuple(info.simulate_change))`를 돌려준다. 정리 단계에서 `잠김.bin` 권한을 0o644로 되돌린다.

```python
def test_status_and_reasons(demo_prepared):
    e = explain(demo_prepared, 2 * 1024**2)
    by = {f["rel"]: f for f in e["files"]}
    assert by["Downloads/보고서.pdf"]["status"] == "삭제 추천" and by["Downloads/보고서.pdf"]["kept_rel"] == "Documents/보고서.pdf"
    assert by["Documents/중요/계약서.docx"]["status"] == "보호"
    assert by["Downloads/잠김.bin"]["status"] == "읽기 실패"
    assert by["Desktop/작업중.log"]["status"] == "검사 중 변경" and by["Desktop/작업중.log"]["simulated"]
    assert math.isclose(sum(by["Pictures/사진.png"]["importance"][k] for k in ("wt", "wr", "wl")),
                        by["Pictures/사진.png"]["importance"]["total"])
    json.dumps(e)

def test_target_zero_deletes_nothing(demo_prepared):
    e = explain(demo_prepared, 0)
    assert all(f["status"] != "삭제 추천" for f in e["files"]) and e["stage1"]["order"] == []

def test_unreachable_target(demo_prepared):
    e = explain(demo_prepared, 10**12)
    assert not next(s for s in e["strategies"] if s["name"] == e["best"])["reached"]

def test_exhaustive_modes(demo_prepared):
    assert explain(demo_prepared, 2 * 1024**2)["exhaustive"]["status"] == "done"     # 후보 ≤ 16
    many = replace(demo_prepared, stage2=demo_prepared.stage2 + [cand(f"x{i}", 1, 1) for i in range(10)])
    assert explain(many, 10**6)["exhaustive"]["status"] == "button"
    assert explain(many, 10**6, run_exhaustive=True)["exhaustive"]["status"] == "done"

def test_tree_includes_excluded(demo_prepared):
    assert any(r.get("excluded") and r["name"] == ".DS_Store" for r in explain(demo_prepared, 0)["tree"])
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현** — `run_strategies`로 세 전략, `best`로 추천. 파일 상태는 추천 전략의 `chosen` 집합 → "삭제 추천", 아니면 `changed` → "검사 중 변경", `unreadable` → "읽기 실패", 보호 → "보호", 나머지 "남김". 2단계 순서는 각 `Selection.chosen`에서 1단계 이후 부분. 완전탐색: `run_exhaustive`가 None이면 후보 수로 자동 판정(≤16 실행, ≤22 "button", 그 외 "skipped"), True면 ≤22일 때 실행. `need ≤ 0`이면 완전탐색은 `done`에 빈 선택. 이유 문자열은 `report.reasons_text`와 같은 규칙(중복 사본이면 남는 파일 포함)을 쓰되 `reasons`는 목록 그대로, `kept_rel`은 별도 필드.
- [ ] **Step 4: 통과 확인** — 전체 PASS
- [ ] **Step 5: 커밋** — `feat: 화면용 explain JSON`

---

### Task 6: 브라우저 진입점

**Files:** Create `storage_greedy/webapp.py`, `tests/test_webapp.py`

**Interfaces:**
- Produces (모두 JSON 문자열 반환, 오류는 `{"error": "한국어 메시지"}`):
  - `load_demo(now: float, base: str = "/demo") -> str` — `make_demo` 후 `prepare`, `{"ok": true, "hint_target": …}`
  - `load_folder(root: str, now: float) -> str` — 파일 0개면 `{"error": "분석할 파일이 없습니다"}`
  - `configure(protect: list[str] | None = None, mode: str | None = None) -> str` — 보호 목록(상대 경로)·모드를 바꾸고 다시 `prepare`
  - `toggle_protect(rel: str) -> str` — 보호 목록에 넣거나 빼고 다시 `prepare`
  - `run(target: int, run_exhaustive: bool | None = None) -> str` — `explain` 결과(JSON). target < 0이면 오류
  - `UPLOAD_LIMIT_BYTES = 200 * 1024**2`, `UPLOAD_LIMIT_FILES = 2000`, `check_upload(total_bytes: int, count: int) -> str | None`(초과 시 한국어 메시지)

- [ ] **Step 1: 실패하는 테스트**

```python
def test_demo_flow_and_protect_toggle(tmp_path):
    assert json.loads(webapp.load_demo(NOW, str(tmp_path / "demo")))["ok"]
    e = json.loads(webapp.run(2 * 1024**2))
    rel = next(f["rel"] for f in e["files"] if f["status"] == "삭제 추천")
    webapp.toggle_protect(rel)
    e2 = json.loads(webapp.run(2 * 1024**2))
    assert next(f for f in e2["files"] if f["rel"] == rel)["status"] == "보호"
    webapp.toggle_protect(rel)
    assert next(f for f in json.loads(webapp.run(2 * 1024**2))["files"] if f["rel"] == rel)["status"] != "보호"

def test_errors(tmp_path):
    (tmp_path / "empty").mkdir()
    assert "error" in json.loads(webapp.load_folder(str(tmp_path / "empty"), NOW))
    assert "error" in json.loads(webapp.run(-1))
    assert webapp.check_upload(300 * 1024**2, 10) and webapp.check_upload(10, 3000)
    assert webapp.check_upload(10, 10) is None
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현** — 모듈 전역 상태 하나(`_state`: root, protect(상대 경로), mode, simulate, prepared, demo 여부). 보호 목록은 상대 경로로 보관하고 `prepare` 전에 절대 경로로 바꾼다. 데모는 `simulate_change`를 넘기되, 한 번 바뀐 파일은 다음 `prepare`에서 다시 해시해도 같은 시뮬레이션이 일어나야 하므로 시뮬레이션 대상은 매번 다시 넘긴다.
- [ ] **Step 4: 통과 확인** — 전체 PASS
- [ ] **Step 5: 커밋** — `feat: 브라우저용 webapp 진입점`

---

### Task 7: 빌드 도구와 탐색 모드 화면

**Files:** Create `tools/build_app.py`, `app/template.html`, `tests/test_build_app.py`; 생성 `app/storage_greedy_app.html`

**Interfaces:**
- Produces: `build(template: str, package_dir: str, out: str) -> None`. 템플릿의 `/*PY_SOURCES*/null`을 `{"파일이름.py": "소스", …}` JSON으로 바꾼다(`</script>` 문자열은 `<\/script>`로 이스케이프).

- [ ] **Step 1: 실패하는 테스트**

```python
def test_build_embeds_all_sources(tmp_path):
    out = tmp_path / "app.html"
    build_app.build("app/template.html", "storage_greedy", str(out))
    html = out.read_text(encoding="utf-8")
    sources = json.loads(re.search(r'<script id="py-sources" type="application/json">(.*?)</script>', html, re.S).group(1))
    for py in Path("storage_greedy").glob("*.py"):
        assert sources[py.name] == py.read_text(encoding="utf-8")
    assert "/*PY_SOURCES*/" not in html and "v314.0.8" in html

def test_committed_app_is_up_to_date(tmp_path):
    out = tmp_path / "app.html"
    build_app.build("app/template.html", "storage_greedy", str(out))
    assert out.read_text(encoding="utf-8") == Path("app/storage_greedy_app.html").read_text(encoding="utf-8")
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 구현 — 빌드 도구**: 위 시그니처. `python tools/build_app.py`로 실행하면 기본 경로로 만든다.
- [ ] **Step 4: 구현 — 탐색 모드 화면** (`app/template.html`, 순수 JS, 설계 5.2 스케치 구성)
  - 시작: 로딩 표시 → `loadPyodide` → `loadPackage("pillow")` → 소스를 `/app/storage_greedy/`에 쓰고 `sys.path`에 `/app` 추가 → `webapp.load_demo(Date.now()/1000)` → `run(DEMO_TARGET_HINT)`.
  - 상단: 제목, [탐색 | 발표] 탭, 지울 용량 입력(숫자 `min=0 step=0.1` + 단위 B/KB/MB/GB, 기본 MB). 입력 후 300ms 뒤 `run`. 숫자가 아니거나 음수면 마지막 결과를 유지하고 입력칸 아래에 "0 이상의 숫자를 입력하세요".
  - 유사 사진 모드 라디오(자동/직접 확인) → `configure(mode=…)` 후 `run`.
  - 왼쪽: [트리맵 | 트리 목록] 탭. 트리맵은 `treemap` 사각형을 상태색(삭제 추천 빨강, 남김 파랑회색, 보호 초록, 검사 중 변경·읽기 실패 주황)으로 그린 SVG, 파일을 누르면 선택. 트리 목록은 `tree`를 들여쓰기 목록으로, 제외 항목은 회색 기울임 + "분석 제외".
  - 오른쪽 상세: 경로·크기·상태·단계, 이유 목록(중복 사본은 "남는 파일: …"), 중요도 막대(wt/wr/wl 세 색 + 숫자), 삭제 손실, 같은 중복·유사 묶음 파일 목록(누르면 그 파일로 이동, 트리맵에서 함께 테두리 강조), 시뮬레이션이면 배지, [이 파일 보호하기 / 보호 해제] → `toggle_protect` 후 `run`.
  - 하단: 요약 한 줄(예상 확보 / 목표 / 손실 합 / 추천 전략, 미달이면 "목표 확보 불가"), 보는 전략 선택(기본 추천 전략; 바꾸면 그 전략의 선택으로 상태색만 다시 칠함 — 1단계 순서 + 그 전략의 2단계 순서 집합), 전략 비교 막대(손실 합) + 완전탐색 결과(상태가 "button"이면 [완전탐색 실행] → `run(target, true)`), 추천 목록 표, 읽지 못한 항목·검사 중 변경 목록, 경고, 논리 용량 안내 문구.
  - 범례 고정 표시. 모든 사용자 문자열은 `textContent`.
- [ ] **Step 5: 빌드와 통과 확인** — `.venv/bin/python tools/build_app.py` → 전체 `pytest -q` PASS
- [ ] **Step 6: 브라우저 확인** — 내장 브라우저로 `app/storage_greedy_app.html`을 열어 확인: 데모가 로드되고 2MB 결과가 보임; 0 입력 시 모두 남김; 1000GB 입력 시 "목표 확보 불가"; "abc"·"-1" 입력 시 안내 + 결과 유지; `<b>&"메모".txt`가 글자 그대로 보임; 파일 선택 시 이유·중요도 막대·남는 파일 표시; 보호 토글 반영; 전략 바꾸기 반영; 콘솔 오류 없음. (file:// 열기가 막히면 `python -m http.server`로 로컬 확인하고 판정 기록.)
- [ ] **Step 7: 커밋** — `feat: 빌드 도구와 탐색 모드 화면`

---

### Task 8: 발표 모드

**Files:** Modify `app/template.html`; 재생성 `app/storage_greedy_app.html`

- [ ] **Step 1: 구현** — [발표] 탭: 화면 위에 단계 카드(번호·제목·핵심 한 줄·짧은 설명 2~3줄)와 [이전 / 다음], 단계별로 화면 일부만 강조(나머지는 흐리게). 데이터는 같은 `run` 결과를 쓴다. 단계 내용은 설계 5.3 표 그대로:
  1. 스캔 — 트리 목록 표시, 제외 항목 흐리게, 보호 자물쇠, "재귀 대신 스택, 해시 테이블" 설명
  2. 중요도 — 파일별 중요도 막대 목록(높은 순), 가중치 0.5/0.3/0.2
  3. 중복 — `dup.size_groups` → `dup.groups`(hash8) → 남는 파일/사본 화살표
  4. 유사 사진 — 묶음별 64칸 비트 격자(대표와 다른 칸 강조), 거리, T=14, 대표
  5. 1단계 — 목표 대비 게이지가 `stage1.order` 순서로 채워짐(다음 누를 때마다 한 칸씩 채우지 않고 한 번에, 순서 번호 표시)
  6. 2단계 — 세 전략 열에 `stage2_order`를 번호와 함께 나란히, 부족분 표시
  7. 평가 — 비교표(목표 확보, 손실 합, 초과량, 파일 수)와 추천 강조, 완전탐색(최적)과 같은지
  - 목표 용량 입력은 발표 중에도 동작(단계 유지한 채 다시 그림). 키보드 ←/→로도 이동.
- [ ] **Step 2: 빌드·테스트** — `python tools/build_app.py` → `pytest -q` PASS(빌드 최신 테스트 포함)
- [ ] **Step 3: 브라우저 확인** — 7단계를 모두 넘기며 각 단계 강조·문구가 맞는지, 단계 4에서 유사 묶음 격자, 단계 6에서 세 전략 순서, 단계 7에서 추천 강조; 발표 중 용량 변경 반영; 콘솔 오류 없음.
- [ ] **Step 4: 커밋** — `feat: 7단계 발표 모드`

---

### Task 9: 내 폴더 불러오기

**Files:** Modify `app/template.html`; 재생성 `app/storage_greedy_app.html`

- [ ] **Step 1: 구현** — 상단 [내 폴더 불러오기] → `<input type="file" webkitdirectory multiple>`. 먼저 합계 크기·개수로 `check_upload` 호출, 초과면 안내만. 통과하면 `/upload` 아래를 비우고(가상 폴더) 각 파일을 `webkitRelativePath`대로 쓰고 `os.utime`으로 `lastModified`(초)를 열람·수정 시각에 넣은 뒤 `load_folder("/upload/<최상위 폴더>", now)` → `run(현재 목표)`. 진행 중 "불러오는 중 n/N" 표시. 오류면 안내하고 이전 상태 유지. 안내 문구(설계 5.4)와 [데모로 돌아가기].
- [ ] **Step 2: 빌드·테스트** — 빌드 → `pytest -q` PASS
- [ ] **Step 3: 브라우저 확인** — 작은 테스트 폴더(스크래치패드에 생성)를 불러와 분석되는지(파일 선택 대화상자는 사용자 조작이 필요하므로, 자동 확인이 어려우면 JS 콘솔에서 같은 함수에 가짜 File 목록을 넣어 확인), 빈 폴더 안내, 데모로 돌아가기.
- [ ] **Step 4: 커밋** — `feat: 폴더 불러오기`

---

### Task 10: README, SPEC, 마무리

**Files:** Create `README.md`; Modify `SPEC.md`

- [ ] **Step 1: README** — 맨 위에 "시각화 페이지 열기": 저장소에서 `app/storage_greedy_app.html`을 받아(GitHub에서 파일 열기 → Download raw) 더블클릭, Chrome/Edge 권장, 인터넷 필요, 첫 로딩 수 초. 그다음 화면 사용법 5줄, 발표 모드 사용법, CLI 사용법(macOS/Windows 명령 각각: `.venv/bin/python` / `.venv\Scripts\python`), 테스트 실행, 파이썬 코드를 고치면 `python tools/build_app.py`로 다시 빌드. "이 프로그램은 파일을 지우지 않는다" 명시.
- [ ] **Step 2: SPEC** — 2장 출력에 시각화 페이지 항목, 4장 결정 30(시각화는 Pyodide v314.0.8로 같은 파이썬 코드를 브라우저에서 실행, CDN 고정, 알고리즘 JS 재구현 금지, 완전탐색 자동 ≤16·버튼 17~22, 검사 중 변경은 데모에서 시뮬레이션 표시), 3.11 한계에 "첫 로딩에 인터넷 필요".
- [ ] **Step 3: 최종 확인** — `python tools/build_app.py` → `pytest -q` 전체 PASS, 브라우저에서 최종 HTML을 다시 열어 탐색·발표 한 바퀴.
- [ ] **Step 4: 커밋** — `docs: README와 SPEC 결정 30`. push는 사용자에게 확인 후.
