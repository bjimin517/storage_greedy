"""실험으로 정한 SPEC 값 고정 (결정 13, 16)."""
from storage_greedy.exhaustive import MAX_FILES
from storage_greedy.similar import DEFAULT_T


def test_experiment_values():
    assert DEFAULT_T == 14     # 결정 13: dHash 임계값 실험 (오분류 6/555)
    assert MAX_FILES == 22     # 결정 16: 5초 안이면서 메모리 약 400MB 이내
