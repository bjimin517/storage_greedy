# storage_greedy — 저장공간 확보 추천 프로그램

컴퓨팅 핵심 기말 프로젝트 (변지민, 조민규). 확보하고 싶은 용량을 입력하면, 지웠을 때 잃는 가치가 가장 작은 파일 조합을 **추천**합니다. **이 프로그램은 파일을 지우지 않습니다.** 설계와 결정은 [SPEC.md](SPEC.md)에 있습니다.

## 1. 시각화 페이지로 보기 (설치 필요 없음, Windows·Mac 모두)

**바로 열기: https://bjimin517.github.io/storage_greedy/** (Chrome·Edge 권장, 처음 열 때 몇 초 걸림)

파일로 받아서 열고 싶다면:

1. 저장소의 [`app/storage_greedy_app.html`](app/storage_greedy_app.html) 파일을 내려받습니다.
   GitHub에서 파일을 연 뒤 오른쪽 위의 **Download raw file** 버튼을 누르면 됩니다.
2. 내려받은 파일을 **더블클릭**해 Chrome이나 Edge로 엽니다.
3. 처음 열 때 인터넷에서 브라우저용 파이썬(Pyodide, 약 10MB)을 받아 오느라 몇 초 걸립니다. 인터넷 연결이 필요합니다.

### 화면 사용법
- **지울 용량**에 숫자를 넣으면(0부터) 바로 다시 계산합니다. 단위는 B/KB/MB/GB입니다.
- 색: 빨강 = 삭제 추천, 회청색 = 남김, 초록 = 보호, 주황 = 검사 중 변경·읽기 실패, 회색 = 분석 제외(숨김·시스템).
- 트리맵이나 트리 목록에서 **파일을 누르면** 오른쪽에 이유, 중요도 구성(종류·최근성·위치), 삭제 손실, 같은 내용으로 남는 파일이 나옵니다. **이 파일 보호하기**를 누르면 보호한 뒤 다시 계산합니다.
- 아래쪽에서 세 가지 그리디 전략과 완전탐색(최적) 결과를 비교하고, 표의 전략을 누르면 그 전략의 선택으로 화면이 바뀝니다.
- **유사 사진: 직접 확인**을 고르면 비슷한 사진을 자동으로 지우지 않고 묶음만 보여 줍니다.
- 처음에는 모든 경우가 들어 있는 **데모 폴더**(브라우저 안의 가상 폴더)를 분석합니다. "검사 중 변경" 파일은 시연용 **시뮬레이션**입니다.
- **내 폴더 불러오기**로 테스트용 폴더를 고를 수 있습니다. 파일은 브라우저 안에만 복사되고 원본은 바뀌지 않습니다(최대 200MB, 파일 2,000개).

### 발표 모드
위쪽 **발표** 탭을 누르면 스캔 → 중요도 → 중복 → 유사 사진 → 1단계 → 2단계 → 평가의 7단계를 **다음/이전** 버튼(또는 키보드 ←/→)으로 넘기며 볼 수 있습니다. 발표 중에도 지울 용량을 바꿀 수 있습니다.

## 2. 명령줄로 실행하기 (Python 3.14 필요)

```bash
git clone https://github.com/bjimin517/storage_greedy.git
cd storage_greedy
python3 -m venv .venv
```

| | macOS | Windows (PowerShell) |
|---|---|---|
| 설치 | `.venv/bin/pip install -r requirements.txt` | `.venv\Scripts\pip install -r requirements.txt` |
| 실행 | `.venv/bin/python main.py <폴더> --target 2MB` | `.venv\Scripts\python main.py <폴더> --target 2MB` |
| 테스트 | `.venv/bin/python -m pytest -q` | `.venv\Scripts\python -m pytest -q` |

주요 옵션: `--protect <경로>`(여러 개면 반복), `--similar auto|review`, `--depth 3|all`, `--json 결과.json`, `--html 결과.html`. 인자 없이 실행하면 폴더와 용량을 물어봅니다. Pillow가 설치되어 있지 않으면 설치할지 묻고, 동의하면 설치한 뒤 유사 사진까지 분석합니다(거절하면 유사 사진만 건너뜀). SPEC에 따라 실험·시연은 테스트용 폴더에서만 합니다.

> 테스트 중 일부(권한 오류 재현 등)는 macOS·Linux 기준이라 Windows에서는 건너뛰거나 실패할 수 있습니다. 시각화 페이지는 Windows에서도 그대로 동작합니다.

## 3. 파이썬 코드를 고친 뒤

시각화 페이지는 `storage_greedy/` 소스를 HTML 안에 넣어 만듭니다. 파이썬 코드를 고치면 다시 빌드하세요.

```bash
.venv/bin/python tools/build_app.py
```

`tests/test_build_app.py`가 커밋된 HTML이 최신 소스를 담고 있는지 확인합니다.

## 구성

| 경로 | 내용 |
|---|---|
| `storage_greedy/` | 스캔(스택·해시 테이블), 중요도, 중복·유사 사진, 후보, 그리디·완전탐색, 출력 |
| `storage_greedy/explain.py`, `webapp.py`, `demo.py` | 시각화 페이지용 JSON, 브라우저 진입점, 데모 폴더 |
| `app/template.html` → `app/storage_greedy_app.html` | 시각화 페이지 (빌드 결과물) |
| `experiments/` | T(유사 임계값), 완전탐색 상한, 그리디-최적 격차, 네 상황 비교, 후보가 많을 때의 DP 비교, 단순 규칙(오래된 순) 비교 실험 |
| `docs/superpowers/` | 설계와 구현 계획 |
