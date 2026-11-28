# storage_greedy 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 목표 확보 용량을 받아 폴더를 스캔하고, 중복·유사·저중요도 파일 중 삭제 손실이 가장 작은 조합을 근거와 함께 추천하는(삭제는 하지 않는) 명령줄 프로그램을 만든다.

**Architecture:** `storage_greedy/` 패키지를 파이프라인 단계별 모듈로 나눈다: 스캔(트리+해시 테이블) → 중요도 → 중복·유사 탐지 → 삭제 후보 → 1·2단계 선택(그리디 3전략, 완전탐색 검증) → 출력(터미널·JSON·HTML). 모든 트리 작업은 명시적 스택, 파일 정보는 직접 구현한 체이닝 해시 테이블에 둔다. 시각 의존 계산은 `now`를 인자로 받아 테스트에서 고정한다.

**Tech Stack:** Python 3.14 (`.venv`), 표준 라이브러리, Pillow 13.0.0, pytest 9.2.0

**Spec:** `SPEC.md` (결정 1~29). 각 작업은 해당 SPEC 절을 함께 읽는다.

## Global Constraints

- **삭제·이동 코드 금지**: `os.remove`, `os.unlink`, `shutil.rmtree`, `shutil.move`, `os.rename`, `send2trash` 등을 프로그램 코드에 쓰지 않는다 (CLAUDE.md).
- 테스트·실험은 pytest `tmp_path` 또는 메모리 트리에서만. 실제 홈·바탕화면·다운로드를 스캔하는 명령은 실행 전에 사용자에게 묻는다.
- 트리 순회·용량 계산·출력·JSON 저장/복원·트리맵은 **재귀 금지, 명시적 스택** (결정 1, 21). `os.walk`·`Path.rglob`·`itertools` 금지.
- 외부 라이브러리는 Pillow만 (결정 17). Pillow는 `similar.py`, `html_report.py`에서만 import하고 없으면 경고 후 건너뛴다.
- 함수마다 짧은 한국어 docstring, 주석·출력 메시지는 한국어.
- 용량 단위는 **1024** (1KB = 1024B). 출력 표기는 B/KB/MB/GB/TB.
- 결과는 항상 같아야 한다: 정렬 시 마지막 기준은 경로 사전순. 해시 테이블은 직접 만든 다항식 문자열 해시를 써서 순회 순서도 실행마다 같게 한다.
- 손실 "같다" 비교: `math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)` (결정 27; `abs_tol`은 0끼리 비교용).
- 실행: `.venv/bin/python -m pytest` (프로젝트 루트). 커밋은 작업마다 1회. 원격(GitHub) 연결·push는 사용자가 요청할 때만.
- SPEC 값(그대로 사용): 가중치 0.5/0.3/0.2, 종류표·위치표(3.5절), 최근성표(7/30/90/180/365일 → 100/80/60/40/20, 초과 10, "이내"는 ≤), 유사 기본 T=10, `--depth` 기본 3.

## Review Focus

1. **크기 0인 파일**: 지워도 공간이 안 생기고, 내용이 모두 같아 서로 "중복"이 된다. 전략 3에서는 0으로 나누게 된다 → 중복 탐지와 삭제 후보에서 제외한다 (작업 6, 8 테스트).
2. **목표를 채울 수 없음** (후보 전체 < 목표): 모든 전략이 `reached=False`이고 후보 전체를 고른다. 출력에 "목표 확보 불가"를 표시한다 (작업 9, 11 테스트).
3. **보호 경로 형태**: 폴더 지정(하위 전체 보호), 상대 경로, 끝 슬래시, 존재하지 않는 경로(경고만) (작업 4 테스트).
4. **Pillow가 못 여는 이미지** (깨진 파일, 플러그인 없는 .heic): 프로그램이 멈추지 않고 그 파일만 유사 판정에서 빠지며 "지문 계산 실패"로 보고된다 (작업 7 테스트).
5. **위치 점수는 스캔 루트 기준**: 루트 바깥 경로(예: Linux의 `/tmp/pytest-…`)의 폴더 이름이 점수에 섞이면 모든 파일이 L=10이 된다 → 루트 폴더 이름 + 루트 아래 폴더들만 본다 (작업 5 테스트).

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `storage_greedy/sizes.py` | 용량 문자열 해석·표시 |
| `storage_greedy/hashtable.py` | 체이닝 해시 테이블 `HashTable`, `FileInfo`, `FileTable` |
| `storage_greedy/tree.py` | `Node`, 스택 기반 후위 용량 계산·전위 순회·출력·평평한 JSON 변환 |
| `storage_greedy/scan.py` | `os.scandir` + 스택 스캔, 분석 제외 규칙, 보호 표시, 읽기 오류 |
| `storage_greedy/importance.py` | 종류·위치·최근성 점수, 가중합 |
| `storage_greedy/fileio.py` | 내용 해시, 검사 중 변경 확인 |
| `storage_greedy/duplicates.py` | 크기 → 해시 중복 그룹, 보존/사본 결정 |
| `storage_greedy/similar.py` | dHash, 해밍 거리, 그리디 묶기 |
| `storage_greedy/candidates.py` | 1·2단계 후보와 삭제 손실, 추천 이유 |
| `storage_greedy/select.py` | 1단계 선택, 그리디 3전략, 평가 비교 |
| `storage_greedy/exhaustive.py` | 비트마스크 완전탐색 |
| `storage_greedy/pipeline.py` | `analyze()`로 전체 연결 |
| `storage_greedy/report.py` | 터미널 텍스트, JSON |
| `storage_greedy/html_report.py` | 단일 HTML(트리맵·막대·표·썸네일) |
| `storage_greedy/cli.py`, `main.py` | argparse + 대화형 보충 입력 |
| `tests/builder.py` | 테스트용 폴더 생성기 (CLAUDE.md 요구) |
| `experiments/*.py` | T 결정, 완전탐색 상한 실측, 그리디-최적 격차 |

---

### Task 1: 프로젝트 골격, git, 용량 문자열

**Files:**
- Create: `.gitignore`, `requirements.txt`, `storage_greedy/__init__.py`, `storage_greedy/sizes.py`, `tests/__init__.py`, `tests/test_sizes.py`

**Interfaces:**
- Produces: `parse_size(text: str) -> int`, `format_size(n: int) -> str`, `UNIT = 1024`

- [ ] **Step 1: 저장소 준비**
  `git init`. `.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `.claude/settings.local.json`, `*.html`, `out*.json`. `requirements.txt`: `Pillow==13.0.0`, `pytest==9.2.0`.

- [ ] **Step 2: 실패하는 테스트 작성** (`tests/test_sizes.py`)

```python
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
```

- [ ] **Step 3: 실패 확인** — `.venv/bin/python -m pytest tests/test_sizes.py -v` → ImportError로 FAIL

- [ ] **Step 4: 구현** — `parse_size`: 공백 제거, 숫자부(정수/소수) + 선택 단위(`B`, `K`/`KB`, `M`/`MB`, `G`/`GB`, `T`/`TB`, 대소문자 무시)를 직접 파싱(정규식 허용). 0 이하·형식 오류는 한국어 메시지의 `ValueError`. `format_size`: 1024 미만은 `"N B"`, 그 이상은 소수 한 자리.

- [ ] **Step 5: 통과 확인** — 같은 명령 → PASS

- [ ] **Step 6: 커밋** — `git add -A && git commit -m "feat: 프로젝트 골격과 용량 문자열 해석"`

---

### Task 2: 체이닝 해시 테이블과 FileTable

**Files:**
- Create: `storage_greedy/hashtable.py`, `tests/test_hashtable.py`

**Interfaces:**
- Produces:
  - `class HashTable`: `__init__(capacity: int = 8)`, `put(key: str, value) -> None`, `get(key: str, default=None)`, `__contains__`, `__len__`, `items() -> Iterator[tuple[str, Any]]`, `keys()`, `values()`, 속성 `capacity`, 상수 `LOAD_FACTOR = 0.75`, 메서드 `_hash(key: str) -> int`
  - `@dataclass FileInfo`: `path: str, size: int, ext: str, mtime: float, atime: float, protected: bool, is_dup: bool = False`
  - `class FileTable(HashTable)`: `add(info: FileInfo) -> None`, `by_ext(ext: str) -> list[FileInfo]`, `largest(k: int) -> list[FileInfo]` (크기 내림차순, 같으면 경로순)

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_put_get_and_resize():
    t = HashTable()
    for i in range(1000):
        t.put(f"/k/{i}", i)
    assert len(t) == 1000 and t.get("/k/777") == 777
    assert t.capacity >= 1000 / HashTable.LOAD_FACTOR

def test_overwrite_keeps_len():
    t = HashTable(); t.put("a", 1); t.put("a", 2)
    assert len(t) == 1 and t.get("a") == 2

def test_all_collide_still_works(monkeypatch):
    monkeypatch.setattr(HashTable, "_hash", lambda self, k: 0)
    t = HashTable()
    for k in "abcdef":
        t.put(k, k.upper())
    assert [t.get(k) for k in "abcdef"] == list("ABCDEF")
    assert "z" not in t

def test_hash_is_deterministic():
    assert HashTable()._hash("/a/b") == HashTable()._hash("/a/b")

def test_filetable_queries():
    ft = FileTable()
    ft.add(FileInfo("/r/a.JPG", 5, ".jpg", 0, 0, False))
    ft.add(FileInfo("/r/b.jpg", 9, ".jpg", 0, 0, False))
    ft.add(FileInfo("/r/c.txt", 9, ".txt", 0, 0, False))
    assert [f.path for f in ft.by_ext(".jpg")] == ["/r/a.JPG", "/r/b.jpg"]
    assert [f.path for f in ft.largest(2)] == ["/r/b.jpg", "/r/c.txt"]
```

- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m pytest tests/test_hashtable.py -v` → FAIL

- [ ] **Step 3: 구현** — 버킷은 리스트의 리스트, 각 버킷은 `[key, value]` 쌍 리스트(체이닝). `_hash`: `h = (h * 31 + ord(ch)) % (2**61 - 1)` 다항식 해시(파이썬 `hash()`는 실행마다 바뀌므로 쓰지 않음). 원소 수/용량 > 0.75이면 용량을 2배로 늘려 재배치. `items()`는 버킷 순서대로. `FileInfo.ext`는 소문자로 저장한다는 전제(스캔이 소문자로 넣음).

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 체이닝 해시 테이블과 FileTable`

---

### Task 3: 트리와 스택 순회

**Files:**
- Create: `storage_greedy/tree.py`, `tests/builder.py`, `tests/test_tree.py`

**Interfaces:**
- Consumes: `HashTable` (from_flat에서 경로 → 노드), `format_size`
- Produces:
  - `tests/builder.py`: `chain_tree(depth: int) -> Node` — 메모리 위 깊이 `depth`의 폴더 사슬(`/d0/d1/…`), 맨 끝 폴더에 1바이트 파일 `f`. 실제 폴더는 만들지 않는다.
  - `@dataclass(eq=False) Node`: `name: str, path: str, is_dir: bool, size: int = 0, children: list[Node], parent: Node | None = None`
  - `add_child(parent: Node, child: Node) -> None`
  - `compute_sizes(root: Node) -> None` — 폴더 size = 자식 합 (후위, `(노드, 처리 여부)` 스택)
  - `iter_preorder(root: Node) -> Iterator[tuple[Node, int]]` — (노드, 깊이), 자식은 저장된 순서
  - `count_descendants(node: Node) -> int`
  - `render_tree(root: Node, max_depth: int | None) -> list[str]`
  - `to_flat(root: Node) -> list[dict]` — 키 `path, parent, depth, name, size, is_dir`, 전위 순서
  - `from_flat(rows: list[dict]) -> Node`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
from tests.builder import chain_tree as chain

def test_deep_tree_5000_no_recursion():
    root = chain(5000)
    compute_sizes(root)
    assert root.size == 1
    assert len(render_tree(root, None)) == 5001
    back = from_flat(to_flat(root))
    assert [(n.path, n.size, d) for n, d in iter_preorder(back)] == \
           [(n.path, n.size, d) for n, d in iter_preorder(root)]

def test_flat_parent_before_child():
    rows = to_flat(chain(3)); seen = set()
    for r in rows:
        assert r["parent"] is None or r["parent"] in seen
        seen.add(r["path"])

def test_render_depth_cut():
    root = chain(5); compute_sizes(root)
    lines = render_tree(root, 2)
    assert len(lines) == 4 and "… 하위 3개" in lines[-1]
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 한 줄 형식: `"  " * 깊이 + 이름 + ("/" if 폴더) + "  " + format_size(size)`. `max_depth`(루트=0)에 도달한 폴더에 자식이 있으면 그 아래 줄에 `"  " * (깊이+1) + f"… 하위 {count_descendants(node)}개"`. `from_flat`은 `HashTable`(경로 → 노드)로 부모를 찾아 연결한다(한 번 훑기).

- [ ] **Step 4: 통과 확인** → PASS (재귀 한도 1000을 넘는 깊이라 재귀 구현이면 실패)

- [ ] **Step 5: 커밋** — `feat: 스택 기반 트리 순회와 평평한 JSON 변환`

---

### Task 4: 테스트 폴더 생성기와 스캔

**Files:**
- Create: `tests/conftest.py`, `storage_greedy/scan.py`, `tests/test_scan.py`
- Modify: `tests/builder.py` (`Spec`, `build`, `NOW` 추가)

**Interfaces:**
- Consumes: `Node`, `add_child`, `compute_sizes`, `FileInfo`, `FileTable`
- Produces:
  - `tests/builder.py`: `NOW = 1_800_000_000.0`, `@dataclass Spec(rel: str, content: bytes | None = None, size: int | None = None, mtime_days: float = 0, atime_days: float | None = None)`, `build(root: Path, specs: list[Spec], now: float = NOW) -> None` — `content`가 없으면 `rel`에서 만든 서로 다른 바이트로 `size`만큼 채움(뜻하지 않은 중복 방지), `os.utime(ns=…)`로 수정·열람 시각을 `now - 일수*86400`으로 설정(`atime_days` 없으면 `mtime_days`와 같음)
  - `conftest.py`: 픽스처 `now` → `NOW`
  - `scan.py`: `@dataclass ScanIssue(path: str, reason: str)` (reason ∈ `"권한 없음"`, `"사라짐"`, `"읽기 오류"`), `@dataclass ScanResult(root: Node, files: FileTable, issues: list[ScanIssue], missing_protect: list[str])`, `EXCLUDED_NAMES: frozenset[str]`, `is_excluded(name: str) -> bool`, `scan(root: str, protect: list[str]) -> ScanResult`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_scan_sizes_and_exclusions(tmp_path):
    build(tmp_path, [Spec("a.txt", size=10), Spec("sub/b.txt", size=5),
                     Spec(".hidden/x.txt", size=7), Spec(".env", size=3),
                     Spec(".cache/c.tmp", size=4), Spec("Library/l.txt", size=2),
                     Spec(".DS_Store", size=1)])
    r = scan(str(tmp_path), [])
    assert sorted(os.path.relpath(f.path, tmp_path) for f in r.files.values()) == \
           [".cache/c.tmp", "a.txt", "sub/b.txt"]
    assert r.root.size == 19

def test_symlink_not_followed(tmp_path):
    build(tmp_path, [Spec("real/f.txt", size=8)])
    os.symlink(tmp_path / "real", tmp_path / "link")
    assert scan(str(tmp_path), []).root.size == 8

def test_protect_forms(tmp_path, monkeypatch):
    build(tmp_path, [Spec("keep/x.txt", size=1), Spec("keep/y/z.txt", size=1), Spec("other.txt", size=1)])
    monkeypatch.chdir(tmp_path)
    r = scan(str(tmp_path), ["keep/", "nope"])
    prot = sorted(os.path.relpath(f.path, tmp_path) for f in r.files.values() if f.protected)
    assert prot == ["keep/x.txt", "keep/y/z.txt"]
    assert r.missing_protect == ["nope"]

@pytest.mark.skipif(os.geteuid() == 0, reason="root는 권한 검사를 통과함")
def test_permission_issue(tmp_path):
    build(tmp_path, [Spec("ok.txt", size=1), Spec("locked/s.txt", size=1)])
    os.chmod(tmp_path / "locked", 0)
    try:
        r = scan(str(tmp_path), [])
    finally:
        os.chmod(tmp_path / "locked", 0o755)
    assert [(os.path.basename(i.path), i.reason) for i in r.issues] == [("locked", "권한 없음")]
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 스택에 `(폴더 경로, 폴더 노드)`. 각 폴더는 `os.scandir`로 읽고 항목을 이름순 정렬. `entry.is_symlink()`면 건너뜀. 제외 규칙: 이름이 `.`으로 시작하면 제외하되 정확히 `.cache`인 폴더는 포함, `EXCLUDED_NAMES`(SPEC 3.2절 7개)도 제외. `PermissionError` → `"권한 없음"`, `FileNotFoundError` → `"사라짐"`, 그 외 `OSError` → `"읽기 오류"`. 파일은 `stat(follow_symlinks=False)`로 크기·`st_mtime`·`st_atime`을 **스캔 시점에** 저장(이후 읽기로 열람 시각이 바뀌어도 영향 없음). 보호: 각 보호 경로를 `os.path.abspath`로 정규화. 존재하지 않으면 `missing_protect`. 파일 경로가 그 경로와 같거나 그 아래면 `protected=True`. 끝에 `compute_sizes`.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 테스트 폴더 생성기와 스택 기반 스캔`

---

### Task 5: 중요도

**Files:**
- Create: `storage_greedy/importance.py`, `tests/test_importance.py`
- Modify: `storage_greedy/hashtable.py` (`FileTable.by_category` 추가)

**Interfaces:**
- Consumes: `FileInfo`
- Produces: `W_T, W_R, W_L = 0.5, 0.3, 0.2`, `category_of(ext: str) -> str`, `type_score(ext: str) -> int`, `location_score(path: str, root: str) -> int`, `recency_score(mtime: float, atime: float, now: float) -> int`, `@dataclass(frozen=True) Importance(total: float, t: int, r: int, l: int)`, `importance(info: FileInfo, root: str, now: float) -> Importance`, `FileTable.by_category(cat: str) -> list[FileInfo]`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
D = 86400
def test_recency_boundaries():
    n = 1000 * D
    assert [recency_score(n - d * D, 0, n) for d in (7, 8, 30, 90, 180, 365, 366)] == [100, 80, 80, 60, 40, 20, 10]
    assert recency_score(n - 400 * D, n - 3 * D, n) == 100   # 둘 중 높은 값

def test_type_and_location(tmp_path):
    assert (type_score(".JPG"), type_score(".dmg"), type_score(".xyz")) == (90, 20, 50)
    root = str(tmp_path / "scan")
    assert location_score(f"{root}/Documents/프로젝트/cache/a.bin", root) == 10
    assert location_score(f"{root}/Downloads/x.zip", root) == 30
    assert location_score(f"{root}/misc/x.zip", root) == 50
    assert location_score(str(tmp_path / "Downloads" / "x.zip"), str(tmp_path / "Downloads")) == 30

def test_location_ignores_outside_root():
    assert location_score("/tmp/pytest-1/scan/misc/a.txt", "/tmp/pytest-1/scan") == 50

def w(t, r, l): return W_T * t + W_R * r + W_L * l
def test_design_criteria_C1_C3():
    assert w(90, 10, 50) > w(20, 100, 50)                       # C1
    assert W_R > W_L and W_T > W_R                             # C2, 순서
    assert W_L * (80 - 30) > W_R * 20                          # C3
    assert math.isclose(w(90, 10, 100), 68)                    # SPEC 예시: 오래된 사진
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 표는 SPEC 3.5절 그대로(확장자 소문자 비교). 위치: 검사할 폴더 이름 = `[basename(root)]` + `relpath(dirname(path), root)`의 구성 요소(파일 이름 제외). **가장 깊은 일치**가 이기도록 뒤에서부터 위치표(소문자 비교)를 찾고, 없으면 50. 경과 일수가 음수(미래 시각)면 100.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 중요도 가중합과 C1~C3 점검 테스트`

---

### Task 6: 검사 중 변경 확인과 중복 탐지

**Files:**
- Create: `storage_greedy/fileio.py`, `storage_greedy/duplicates.py`, `tests/test_duplicates.py`

**Interfaces:**
- Consumes: `FileTable`, `FileInfo`, `ScanIssue`
- Produces:
  - `fileio.py`: `stat_sig(path: str) -> tuple[int, int]` (`st_size`, `st_mtime_ns`), `class ChangedDuringCheck(Exception)` (속성 `path`, `what`: `"크기"` | `"수정 시각"` | `"크기, 수정 시각"`), `checked(path: str, fn: Callable[[str], T]) -> T`, `sha256_file(path: str) -> str` (1MiB씩 읽기)
  - `duplicates.py`: `@dataclass Changed(path: str, what: str)`, `@dataclass DupResult(groups: list[list[str]], keeps: set[str], copies: set[str], changed: list[Changed], issues: list[ScanIssue])`, `find_duplicates(files: FileTable, imp: Callable[[str], float]) -> DupResult`

- [ ] **Step 1: 실패하는 테스트 작성** (중요도는 `importance()`로 계산해 넘김)

```python
def run(tmp_path, specs, protect=()):
    build(tmp_path, specs); r = scan(str(tmp_path), list(protect))
    imp = lambda p: importance(r.files.get(p), str(tmp_path), NOW).total
    return r, find_duplicates(r.files, imp)

def test_keep_higher_importance(tmp_path):
    _, d = run(tmp_path, [Spec("Documents/a.txt", b"x" * 100), Spec("Downloads/a.txt", b"x" * 100)])
    assert {os.path.relpath(p, tmp_path) for p in d.keeps} == {"Documents/a.txt"}
    assert {os.path.relpath(p, tmp_path) for p in d.copies} == {"Downloads/a.txt"}

def test_tie_keeps_more_recent(tmp_path):
    _, d = run(tmp_path, [Spec("p/a.bin", b"y" * 50, mtime_days=100, atime_days=100),
                          Spec("q/a.bin", b"y" * 50, mtime_days=100, atime_days=99)])
    assert {os.path.relpath(p, tmp_path) for p in d.keeps} == {"q/a.bin"}

def test_protected_member_means_no_keep(tmp_path):
    _, d = run(tmp_path, [Spec("p/a", b"z" * 9), Spec("q/a", b"z" * 9)], protect=[str(tmp_path / "p")])
    assert d.keeps == set() and {os.path.relpath(p, tmp_path) for p in d.copies} == {"q/a"}

def test_same_size_different_content_not_dup(tmp_path):
    _, d = run(tmp_path, [Spec("a", b"1" * 10), Spec("b", b"2" * 10)])
    assert d.groups == []

def test_zero_byte_files_ignored(tmp_path):
    _, d = run(tmp_path, [Spec("a", b""), Spec("b", b"")])
    assert d.groups == []

def test_changed_during_hash(tmp_path, monkeypatch):
    real = fileio.sha256_file
    def grow(p):
        if p.endswith("b"): open(p, "ab").write(b"!")
        return real(p)
    monkeypatch.setattr(fileio, "sha256_file", grow)
    _, d = run(tmp_path, [Spec("a", b"k" * 20), Spec("b", b"k" * 20)])
    assert [(os.path.basename(c.path), "크기" in c.what) for c in d.changed] == [("b", True)]
    assert d.groups == []
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 크기 0은 건너뜀. 크기별로 묶고(보조 사전은 `dict` 허용), 2개 이상인 크기 그룹만 `checked(p, fileio.sha256_file)`로 해시(테스트가 바꿔 끼울 수 있게 `fileio.sha256_file`을 모듈 경로로 호출). 바뀐 파일은 `changed`, `OSError`는 `issues`에 넣고 둘 다 그룹에서 뺀다. 해시가 같은 2개 이상이 중복 그룹이 되고(그룹은 경로순, 그룹 목록은 첫 경로순), 구성원의 `is_dup=True`. 보존 파일: 보호 파일이 하나라도 있으면 보존 없음(보호 파일이 남음) + 비보호 전부 사본. 아니면 `(-중요도, -max(mtime, atime), 경로)` 최소인 파일이 보존 파일(결정 7), 나머지가 사본.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 검사 중 변경 확인과 중복 탐지`

---

### Task 7: 유사 사진

**Files:**
- Create: `storage_greedy/similar.py`, `tests/test_similar.py`

**Interfaces:**
- Consumes: `checked`, `ChangedDuringCheck`, `Changed`, `ScanIssue`, `FileTable`, `category_of`
- Produces: `PIL_AVAILABLE: bool`, `DEFAULT_T = 10`, `dhash(path: str) -> int`, `pixel_count(path: str) -> int`, `hamming(a: int, b: int) -> int`, `@dataclass SimilarGroup(rep: str, members: list[tuple[str, int]])` (대표 제외, `(경로, 거리)` 경로순), `group_similar(paths: list[str], hashes: dict[str, int], priority: Callable[[str], tuple], T: int) -> list[SimilarGroup]`, `@dataclass SimilarResult(groups: list[SimilarGroup], changed: list[Changed], failed: list[ScanIssue], skipped: bool)`, `find_similar(files: FileTable, imp: Callable[[str], float], exclude: set[str], T: int = DEFAULT_T) -> SimilarResult`

- [ ] **Step 1: 실패하는 테스트 작성** (테스트 이미지는 Pillow로 `tmp_path`에 생성)

```python
def gradient(path, w=64, h=64, flip=False):
    img = Image.new("L", (w, h))
    img.putdata([(255 - x * 4 if flip else x * 4) for y in range(h) for x in range(w)])
    img.save(path)

def test_hamming():
    assert hamming(0b1011, 0b0001) == 2 and hamming(5, 5) == 0

def test_dhash_exact(tmp_path):
    gradient(tmp_path / "g.png"); gradient(tmp_path / "f.png", flip=True)
    assert dhash(str(tmp_path / "g.png")) == 0
    assert hamming(dhash(str(tmp_path / "g.png")), dhash(str(tmp_path / "f.png"))) == 64

def test_group_no_chaining():
    h = {"A": 0b0, "B": 0b111, "C": 0b111111}          # A-B 3, B-C 3, A-C 6
    groups = group_similar(["A", "B", "C"], h, priority=lambda p: (p,), T=3)
    assert [(g.rep, g.members) for g in groups] == [("A", [("B", 3)])]

def test_unreadable_image_reported(tmp_path):
    (tmp_path / "bad.jpg").write_bytes(b"not an image")
    gradient(tmp_path / "g.png")
    r = scan(str(tmp_path), [])
    res = find_similar(r.files, lambda p: 50.0, exclude=set())
    assert [os.path.basename(i.path) for i in res.failed] == ["bad.jpg"]

def test_without_pillow_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(similar, "PIL_AVAILABLE", False)
    gradient(tmp_path / "g.png")
    res = find_similar(scan(str(tmp_path), []).files, lambda p: 50.0, exclude=set())
    assert res.skipped and res.groups == []
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — `dhash`: `Image.open(path).convert("L").resize((9, 8))`까지만 Pillow. 각 행에서 `왼쪽 > 오른쪽`이면 1인 비트 64개를 직접 만든다(행 우선, 왼쪽부터 상위 비트). `hamming`: `x = a ^ b`에서 `x &= x - 1`을 반복해 센다. `group_similar`: `priority` 오름차순으로 미배정 사진을 대표로 뽑고, 대표와 거리 ≤ T인 미배정 사진을 넣는다. 그룹원이 없는 대표는 결과에서 뺀다. `find_similar`: 사진은 `category_of(ext) == "사진"`이면서 크기 > 0이고 `exclude`(중복 사본, 검사 중 변경)에 없는 파일. 지문과 픽셀 수는 `checked`로 계산하고, 바뀌면 `changed`, Pillow 예외나 `OSError`면 `failed`(이유 `"지문 계산 실패"`). 대표 우선순위 키는 `(not protected, -픽셀 수, -중요도, -max(mtime, atime), 경로)`. `PIL_AVAILABLE`이 False면 `SimilarResult([], [], [], skipped=True)`.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: dHash 유사 사진 그리디 묶기`

---

### Task 8: 삭제 후보와 삭제 손실

**Files:**
- Create: `storage_greedy/candidates.py`, `tests/test_candidates.py`

**Interfaces:**
- Consumes: `FileTable`, `Importance`, `DupResult`, `SimilarResult`, `SimilarGroup`
- Produces: `@dataclass Candidate(path: str, size: int, importance: float, loss: float, reasons: list[str], requires: frozenset[str] = frozenset())`, `build_candidates(files: FileTable, imp: dict[str, Importance], dup: DupResult, sim: SimilarResult | None, mode: str, T: int, excluded: set[str]) -> tuple[list[Candidate], list[Candidate]]` (1단계는 선택 순서대로, 2단계는 경로순)

- [ ] **Step 1: 실패하는 테스트 작성** (작은 `FileTable`·`DupResult`·`SimilarResult`를 직접 만들어 넘김)

```python
def mk(entries):  # (경로, 크기, 중요도, 최근 시각, 보호)
    ft, imp = FileTable(), {}
    for p, size, total, recent, prot in entries:
        ft.add(FileInfo(p, size, os.path.splitext(p)[1], recent, recent, prot))
        imp[p] = Importance(total, 50, 50, 50)
    return ft, imp

def dup(keeps=(), copies=()): return DupResult([], set(keeps), set(copies), [], [])

def test_stage1_order_and_zero_loss():
    ft, imp = mk([("c1", 5, 30, 100, False), ("c2", 5, 30, 200, False), ("c3", 5, 20, 300, False)])
    s1, _ = build_candidates(ft, imp, dup(copies={"c1", "c2", "c3"}), None, "auto", 10, set())
    assert [c.path for c in s1] == ["c3", "c1", "c2"]
    assert all(c.loss == 0 and "중복 사본" in c.reasons for c in s1)

def test_keep_goes_to_stage2_with_label():
    ft, imp = mk([("k", 5, 70, 0, False), ("c", 5, 30, 0, False)])
    _, s2 = build_candidates(ft, imp, dup(keeps={"k"}, copies={"c"}), None, "auto", 10, set())
    assert [(c.path, c.loss) for c in s2] == [("k", 70)]
    assert "마지막 남은 사본" in s2[0].reasons

def sim_case(mode):
    ft, imp = mk([("M.jpg", 9, 80, 0, False), ("R.jpg", 9, 90, 0, False)])
    sim = SimilarResult([SimilarGroup("R.jpg", [("M.jpg", 0)])], [], [], False)
    _, s2 = build_candidates(ft, imp, dup(), sim, mode, 10, set())
    return {c.path: c for c in s2}

def test_similar_losses_auto():
    cand, m_loss = sim_case("auto"), 80 * 1 / 11
    assert math.isclose(cand["M.jpg"].loss, m_loss)
    assert math.isclose(cand["R.jpg"].loss, 90 + (80 - m_loss))
    assert cand["R.jpg"].requires == frozenset({"M.jpg"})

def test_review_mode_no_discount():
    cand = sim_case("review")
    assert (cand["M.jpg"].loss, cand["R.jpg"].loss, cand["R.jpg"].requires) == (80, 90, frozenset())

def test_excluded_protected_zero_size_absent():
    ft, imp = mk([("p", 5, 50, 0, True), ("x", 5, 50, 0, False), ("z", 0, 50, 0, False), ("ok", 5, 50, 0, False)])
    s1, s2 = build_candidates(ft, imp, dup(), None, "auto", 10, {"x"})
    assert [c.path for c in s1 + s2] == ["ok"]

def test_reason_labels():
    ft = FileTable(); ft.add(FileInfo("a.dmg", 5, ".dmg", 0, 0, False))
    _, s2 = build_candidates(ft, {"a.dmg": Importance(19.0, 20, 10, 30)}, dup(), None, "auto", 10, set())
    assert {"오래됨", "낮은 중요도 유형"} <= set(s2[0].reasons)
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 보호, `excluded`, 크기 0은 모두 제외. 1단계 = `dup.copies`, 정렬 키 `(중요도, max(mtime, atime), 경로)`, loss 0. 2단계 = 나머지 전부(`dup.keeps` 포함). 기본 loss = 중요도. `mode == "auto"`이고 `sim`이 있으면: 비대표 loss = 중요도 × (d+1)/(T+1). 대표(비보호)의 loss = 중요도 + Σ(비대표 중요도 − 비대표 loss), `requires` = 2단계에 있는 비대표 경로들. 이유 라벨: `"중복 사본"`, `"마지막 남은 사본"`(보존 파일), `"유사 사진"`(비대표), `"유사 사진 묶음의 대표"`, `"오래됨"`(R ≤ 20), `"낮은 중요도 유형"`(T ≤ 20).

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 삭제 후보와 삭제 손실 계산`

---

### Task 9: 1·2단계 선택과 평가

**Files:**
- Create: `storage_greedy/select.py`, `tests/test_select.py`
- Modify: `tests/builder.py` (`cand` 추가)

**Interfaces:**
- Consumes: `Candidate`
- Produces: `tests/builder.py`의 `cand(path: str, size: int, loss: float, requires=()) -> Candidate` (중요도 = loss, 이유 없음); `@dataclass Selection(name: str, chosen: list[Candidate], target: int)` + 프로퍼티 `secured: int`, `loss: float`, `excess: int` (확보했으면 secured − target, 아니면 0), `count: int`, `reached: bool`; `STRATEGIES: dict[str, Callable[[Candidate], tuple]]` = `{"손실 낮은 순": (loss, path), "큰 파일 순": (-size, path), "손실/크기 낮은 순": (loss/size, path)}`; `select_stage1(stage1: list[Candidate], target: int) -> list[Candidate]`; `greedy(stage2: list[Candidate], need: int, key) -> list[Candidate]`; `run_strategies(stage1, stage2, target) -> list[Selection]`; `compare(a: Selection, b: Selection) -> int`; `best(selections: list[Selection]) -> Selection`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
from tests.builder import cand as C

def test_stage1_stops_at_target():
    assert [c.path for c in select_stage1([C("a", 5, 0), C("b", 5, 0), C("c", 5, 0)], 8)] == ["a", "b"]

def test_stage1_enough_skips_stage2():
    sels = run_strategies([C("a", 10, 0)], [C("x", 1, 1)], 8)
    assert all([c.path for c in s.chosen] == ["a"] for s in sels)

def test_locked_rep_rescan():
    picked = greedy([C("R", 100, 1, requires={"M"}), C("M", 10, 2)], 105, STRATEGIES["큰 파일 순"])
    assert [c.path for c in picked] == ["M", "R"]

def test_unreachable_target():
    sels = run_strategies([], [C("x", 1, 1), C("y", 2, 1)], 100)
    assert all(not s.reached and s.count == 2 for s in sels)

def test_compare_priority():
    a = Selection("a", [C("p", 11, 0.1), C("q", 1, 0.2)], 10)   # 손실 0.3, 초과 2
    b = Selection("b", [C("r", 10, 0.3)], 10)                   # 손실 0.3, 초과 0
    assert best([a, b]).name == "b"                              # 손실이 같으면(부동소수점) 초과량
    c = Selection("c", [C("s", 5, 0.0)], 10)                     # 미달
    assert best([c, a]).name == "a"
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 1단계: 순서대로 넣다가 누적 ≥ target이면 멈춤. `need = target − 1단계 확보량`이 0 이하면 2단계를 건너뜀. `greedy`: key로 정렬한 뒤 앞에서부터 훑으며, `requires`가 모두 선택되지 않은 후보는 건너뛰고 나머지를 추가한다. need에 닿으면 멈춘다. 한 바퀴를 돌았는데 need 미달이고 그 바퀴에 새로 고른 것이 있으면 남은 후보로 다시 훑는다(SPEC 3.7절). `compare`: 결정 27 순서(reached 내림, loss 오름 — 같음은 Global Constraints의 isclose, excess 오름, count 오름). `best`: `functools.cmp_to_key(compare)`로 최소인 것, 완전히 같으면 `STRATEGIES` 순서상 앞선 전략.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 2단계 그리디 선택과 엄격한 우선순위 평가`

---

### Task 10: 완전탐색

**Files:**
- Create: `storage_greedy/exhaustive.py`, `tests/test_exhaustive.py`

**Interfaces:**
- Consumes: `Candidate`, `Selection`, `compare`, `greedy`, `STRATEGIES`
- Produces: `MAX_FILES = 20` (결정 16 실측 전 임시값), `exhaustive(stage2: list[Candidate], need: int) -> list[Candidate]` (후보 수 > `MAX_FILES`면 `ValueError`)

- [ ] **Step 1: 실패하는 테스트 작성**

```python
from tests.builder import cand as C

def test_beats_loss_greedy():
    cands = [C("X", 1, 1), C("Y", 10, 5)]
    assert [c.path for c in greedy(cands, 10, STRATEGIES["손실 낮은 순"])] == ["X", "Y"]  # 손실 6
    assert [c.path for c in exhaustive(cands, 10)] == ["Y"]                              # 손실 5

def test_respects_requires():
    cands = [C("R", 10, 1, requires={"M"}), C("M", 1, 50), C("Z", 10, 30)]
    assert [c.path for c in exhaustive(cands, 10)] == ["Z"]

def test_never_worse_than_greedy_random():
    rng = random.Random(0)
    for _ in range(200):
        cands = [C(f"f{i}", rng.randint(1, 50), rng.randint(10, 100)) for i in range(8)]
        need = rng.randint(1, 200)
        opt = Selection("opt", exhaustive(cands, need), need)
        for key in STRATEGIES.values():
            assert compare(opt, Selection("g", greedy(cands, need, key), need)) <= 0
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — `for mask in range(1, 1 << n)`, 비트를 직접 검사해 부분집합을 만든다. `requires`를 어긴 부분집합은 건너뛴다. `Selection`으로 감싸 `compare`로 최선을 유지한다. `need ≤ 0`이면 `[]`. 결과는 경로순.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 비트마스크 완전탐색`

---

### Task 11: 파이프라인, 터미널 출력, JSON

**Files:**
- Create: `storage_greedy/pipeline.py`, `storage_greedy/report.py`, `tests/test_pipeline.py`, `tests/test_report.py`

**Interfaces:**
- Consumes: 작업 3~9의 공개 함수 전부
- Produces:
  - `@dataclass Analysis(root: str, tree: Node, files: FileTable, imp: dict[str, Importance], dup: DupResult, sim: SimilarResult | None, stage1: list[Candidate], stage2: list[Candidate], selections: list[Selection], best: Selection, target: int, mode: str, T: int, issues: list[ScanIssue], changed: list[Changed], warnings: list[str])`
  - `analyze(root: str, target: int, protect: list[str], mode: str = "auto", T: int = DEFAULT_T, now: float | None = None) -> Analysis`
  - `render_text(a: Analysis, depth: int | None) -> str`, `to_json_dict(a: Analysis) -> dict`, `write_json(a: Analysis, path: str) -> None`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_end_to_end(tmp_path):
    build(tmp_path, [Spec("Documents/r.pdf", b"d" * 4000), Spec("Downloads/r.pdf", b"d" * 4000),
                     Spec("Downloads/setup.dmg", size=3000, mtime_days=400),
                     Spec("Documents/keep.docx", size=5000)])
    a = analyze(str(tmp_path), 6000, [], now=NOW)
    assert [os.path.relpath(c.path, tmp_path) for c in a.best.chosen] == ["Downloads/r.pdf", "Downloads/setup.dmg"]
    assert a.best.reached

def test_text_and_json(tmp_path):
    build(tmp_path, [Spec("a.tmp", size=2048)])
    a = analyze(str(tmp_path), 1024, [], now=NOW)
    text = render_text(a, depth=3)
    assert all(s in text for s in ("예상 확보 용량", "추천 삭제 목록", "전략 비교"))
    assert "목표 확보 불가" in render_text(analyze(str(tmp_path), 10**9, [], now=NOW), depth=3)
    d = json.loads(json.dumps(to_json_dict(a)))
    assert {"target", "tree", "recommendation", "strategies", "issues",
            "changed", "similar_review", "note"} <= d.keys()
    assert d["target"] == 1024 and d["tree"][0]["parent"] is None
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — `analyze` 순서: `scan` → 모든 파일의 `importance` → `find_duplicates` → `find_similar(exclude = 사본 ∪ 검사 중 변경)` → `build_candidates(excluded = 검사 중 변경 경로)` → `run_strategies` → `best`. 경고: Pillow 없음, 존재하지 않는 보호 경로, 읽지 못한 항목이 있으면 "폴더 용량이 실제보다 작을 수 있음". 터미널 출력 절 순서: 폴더 트리(`render_tree`) → 추천 삭제 목록(최선 전략: 경로·크기·중요도·삭제 손실·이유) → 전략 비교(전략명, 예상 확보 용량, 삭제 손실 합, 초과 확보량, 파일 수, 최선 표시) → 읽지 못한 항목/검사 중 변경 → `review` 모드 유사 묶음 → "용량은 논리 크기 기준 예상값" 안내(결정 29). JSON `"note"`에도 같은 안내 문구. 손실은 소수 둘째 자리까지 표시.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: 분석 파이프라인과 터미널·JSON 출력`

---

### Task 12: HTML 리포트

**Files:**
- Create: `storage_greedy/html_report.py`, `tests/test_html_report.py`

**Interfaces:**
- Consumes: `Analysis`, `Node`, `PIL_AVAILABLE`
- Produces: `treemap_rects(root: Node, x: float, y: float, w: float, h: float) -> list[tuple[Node, float, float, float, float]]`, `build_html(a: Analysis) -> str`, `write_html(a: Analysis, path: str) -> None`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_treemap_areas_proportional():
    root = Node("r", "/r", True)
    add_child(root, Node("a", "/r/a", False, size=30)); add_child(root, Node("b", "/r/b", False, size=10))
    compute_sizes(root)
    areas = {n.name: w * h for n, x, y, w, h in treemap_rects(root, 0, 0, 400, 100) if not n.is_dir}
    assert math.isclose(areas["a"] / areas["b"], 3.0)

def test_treemap_deep_no_recursion():
    root = chain_tree(5000); compute_sizes(root)
    assert len(treemap_rects(root, 0, 0, 800, 600)) >= 1

def test_html_escapes_and_has_svg(tmp_path):
    build(tmp_path, [Spec("<b>.txt", size=100)])
    html = build_html(analyze(str(tmp_path), 50, [], now=NOW))
    assert "<svg" in html and "&lt;b&gt;.txt" in html and "<b>.txt" not in html
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 트리맵은 스택으로 하는 slice-and-dice(깊이가 짝수면 가로, 홀수면 세로로 나눔, 크기 0인 노드는 건너뜀). 사각형이 1px보다 작으면 그 아래로 내려가지 않는다. 단일 HTML: `<style>` 인라인, 트리맵 SVG, 전략 비교 막대 SVG(삭제 손실 합), 추천 표, `review` 묶음의 썸네일(Pillow로 128px 축소 → PNG → base64. Pillow가 없으면 생략). 모든 텍스트는 `html.escape`.

- [ ] **Step 4: 통과 확인** → PASS

- [ ] **Step 5: 커밋** — `feat: SVG 트리맵 HTML 리포트`

---

### Task 13: 명령줄과 대화형 입력

**Files:**
- Create: `storage_greedy/cli.py`, `main.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `analyze`, `render_text`, `write_json`, `write_html`, `parse_size`
- Produces: `parse_args(argv: list[str]) -> argparse.Namespace`, `main(argv: list[str] | None = None, input_fn=input) -> int` (성공 0, 입력 오류 2)

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_args_and_outputs(tmp_path, capsys):
    build(tmp_path / "d", [Spec("a.tmp", size=2048)])
    out = tmp_path / "o.json"
    assert main([str(tmp_path / "d"), "--target", "1KB", "--depth", "all", "--json", str(out)]) == 0
    assert json.loads(out.read_text())["target"] == 1024
    assert "추천 삭제 목록" in capsys.readouterr().out

def test_missing_values_are_asked(tmp_path):
    build(tmp_path / "d", [Spec("a.tmp", size=10)])
    answers = iter([str(tmp_path / "d"), "5B"])
    assert main([], input_fn=lambda prompt: next(answers)) == 0

def test_bad_input_returns_2(tmp_path, capsys):
    assert main([str(tmp_path / "nope"), "--target", "1KB"]) == 2
    assert main([str(tmp_path), "--target", "abc"]) == 2
```

- [ ] **Step 2: 실패 확인** → FAIL

- [ ] **Step 3: 구현** — 인자: 위치 인자 `root`(선택), `--target`, `--protect`(nargs="*"), `--similar {auto,review}`(기본 auto), `--depth`(정수 또는 `all` → None, 기본 3), `--json`, `--html`. 빠진 root·target은 `input_fn`으로 한국어 질문. 루트가 폴더가 아니거나 용량이 잘못되면 한국어 오류를 stderr에 쓰고 2를 반환. `main.py`는 `sys.exit(main())`만.

- [ ] **Step 4: 통과 확인** → `.venv/bin/python -m pytest -v` 전체 PASS

- [ ] **Step 5: 커밋** — `feat: 명령줄과 대화형 입력`

---

### Task 14: 실험 스크립트와 SPEC 값 확정

**Files:**
- Create: `experiments/exp_dhash_threshold.py`, `experiments/exp_exhaustive_time.py`, `experiments/exp_greedy_gap.py`, `experiments/results/` (CSV)
- Modify: `storage_greedy/similar.py` (`DEFAULT_T`), `storage_greedy/exhaustive.py` (`MAX_FILES`), `SPEC.md` (3.4, 3.9, 결정 13·16, 5장)

**Interfaces:**
- Consumes: `dhash`, `hamming`, `exhaustive`, `greedy`, `STRATEGIES`, `Selection`, `compare`

- [ ] **Step 1: T 실험** — 고정 시드로 합성 이미지 30장(도형·그라데이션·노이즈)과 변형 4종(50% 축소, JPEG 품질 30 재압축, 밝기 +20%, 가장자리 5% 자르기)을 임시 폴더에 만든다. 원본-변형 거리("유사")와 서로 다른 원본 간 거리("비유사")를 `results/dhash_distances.csv`로 저장한다. 오분류 수(유사 > T + 비유사 ≤ T)가 가장 적은 T(동점이면 작은 값)를 출력한다.
  Run: `.venv/bin/python experiments/exp_dhash_threshold.py` → 마지막 줄 `추천 T = <정수>`

- [ ] **Step 2: 완전탐색 시간** — n = 10, 11, …으로 고정 시드 후보를 만들어 `exhaustive` 1회 시간을 재고 `results/exhaustive_time.csv`에 저장한다. 5초를 처음 넘으면 멈추고 그 직전 n을 출력한다(측정 중에는 `MAX_FILES` 검사를 우회하는 인자 사용).
  Run: `.venv/bin/python experiments/exp_exhaustive_time.py` → `5초 이내 최대 n = <정수>`

- [ ] **Step 3: 그리디-최적 격차** — 후보 12~16개, 1000회(고정 시드). 전략별로 `(그리디 손실 − 최적 손실) / 최적 손실`의 중앙값·최댓값·최적 일치 비율을 낸다. 최적 손실 0인 사례는 (0,0)과 (0, 양수) 건수와 절대 차이로 따로 집계한다(결정 19). 결과는 `results/greedy_gap.csv`와 요약 표.
  Run: `.venv/bin/python experiments/exp_greedy_gap.py` → 전략 3개의 요약 행

- [ ] **Step 4: 값 반영** — Step 1·2 결과를 사용자에게 보여 주고 승인을 받은 뒤 `DEFAULT_T`, `MAX_FILES`를 바꾸고, SPEC 3.4·3.9절, 결정 13·16, 5장 체크박스를 갱신한다. 전체 테스트를 다시 돌려 PASS를 확인한다.

- [ ] **Step 5: 커밋** — `exp: T와 완전탐색 상한 실측, 그리디-최적 격차`

---

## 실행 메모

- 작업 1~10은 앞 작업의 인터페이스에만 의존하는 순서다. 작업 11부터는 전체를 연결한다.
- 작업 14의 값 확정(Step 4)은 팀 결정 사항이므로 반드시 사용자 확인 후 반영한다.
- GitHub 연결은 사용자가 요청하면 그때 `gh repo create`(비공개)로 하고, push도 요청이 있을 때만 한다.
