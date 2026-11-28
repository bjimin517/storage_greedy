"""브라우저(Pyodide)에서 부르는 진입점. 상태를 하나 보관하고 결과를 JSON 문자열로 돌려준다.

화면(자바스크립트)은 이 함수들이 준 JSON을 그리기만 한다. 선택·평가 계산은 모두 파이썬이 한다.
"""
import json
import os

from storage_greedy.demo import DEMO_TARGET_HINT, make_demo
from storage_greedy.explain import explain
from storage_greedy.pipeline import prepare

UPLOAD_LIMIT_BYTES = 200 * 1024**2
UPLOAD_LIMIT_FILES = 2000

_state: dict = {"root": None, "protect": [], "mode": "auto", "simulate": [], "now": None, "prepared": None}


def _ok(**data) -> str:
    """성공 응답."""
    return json.dumps({"ok": True, **data}, ensure_ascii=False)


def _error(message: str) -> str:
    """오류 응답 (화면에 그대로 보여 줄 한국어 문장)."""
    return json.dumps({"error": message}, ensure_ascii=False)


def _reprepare() -> None:
    """현재 폴더·보호 목록·모드로 다시 분석한다 (보호 목록은 루트 기준 상대 경로로 보관)."""
    root = _state["root"]
    protect = [os.path.join(root, rel) for rel in _state["protect"]]
    _state["prepared"] = prepare(root, protect, _state["mode"], now=_state["now"],
                                 simulate_change=tuple(_state["simulate"]))


def load_demo(now: float, base: str = "/demo") -> str:
    """데모 폴더를 만들고 분석한다."""
    info = make_demo(base, now)
    _state.update(root=info.root, mode="auto", now=now, simulate=info.simulate_change,
                  protect=[os.path.relpath(p, info.root) for p in info.protect])
    _reprepare()
    return _ok(hint_target=DEMO_TARGET_HINT)


def load_folder(root: str, now: float) -> str:
    """불러온 폴더를 분석한다. 분석할 파일이 없으면 오류."""
    previous = dict(_state)
    _state.update(root=root, mode="auto", now=now, simulate=[], protect=[])
    try:
        _reprepare()
    except (ValueError, OSError) as error:
        _state.update(previous)
        return _error(str(error))
    if len(_state["prepared"].files) == 0:
        _state.update(previous)
        return _error("분석할 파일이 없습니다.")
    return _ok()


def configure(protect: list[str] | None = None, mode: str | None = None) -> str:
    """보호 목록(상대 경로)이나 유사 사진 모드를 바꾸고 다시 분석한다."""
    if _state["root"] is None:
        return _error("먼저 데모나 폴더를 불러오세요.")
    if protect is not None:
        _state["protect"] = list(protect)
    if mode is not None:
        if mode not in ("auto", "review"):
            return _error("유사 사진 모드는 auto 또는 review입니다.")
        _state["mode"] = mode
    _reprepare()
    return _ok(protect=_state["protect"], mode=_state["mode"])


def toggle_protect(rel: str) -> str:
    """파일 하나를 보호 목록에 넣거나 뺀다."""
    protect = list(_state["protect"])
    if rel in protect:
        protect.remove(rel)
    else:
        protect.append(rel)
    return configure(protect=protect)


def run(target: int, run_exhaustive: bool | None = None) -> str:
    """목표 용량(바이트)에 대한 결과를 화면용 JSON으로 돌려준다."""
    if _state["prepared"] is None:
        return _error("먼저 데모나 폴더를 불러오세요.")
    if target < 0:
        return _error("지울 용량은 0 이상이어야 합니다.")
    result = explain(_state["prepared"], int(target), run_exhaustive)
    result["protect"] = _state["protect"]
    return json.dumps(result, ensure_ascii=False)


def check_upload(total_bytes: int, count: int) -> str | None:
    """불러올 폴더가 너무 크면 안내 문장, 괜찮으면 None."""
    if total_bytes > UPLOAD_LIMIT_BYTES or count > UPLOAD_LIMIT_FILES:
        return (f"폴더가 너무 큽니다 (최대 {UPLOAD_LIMIT_BYTES // 1024**2}MB, 파일 {UPLOAD_LIMIT_FILES}개). "
                "더 작은 테스트 폴더를 골라 주세요.")
    return None
