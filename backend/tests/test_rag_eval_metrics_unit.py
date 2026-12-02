from app.modules.rag.evaluation.metrics import (
    aggregate_retrieval_metrics,
    match_hit,
    normalize_gold_targets,
)


def test_normalize_gold_targets() -> None:
    assert normalize_gold_targets(None) == []
    assert normalize_gold_targets([{"document_id": "3", "chunk_index": "1"}]) == [
        {"document_id": 3, "chunk_index": 1}
    ]
    assert normalize_gold_targets([{"document_id": 2}]) == [{"document_id": 2}]


def test_match_hit_document_level() -> None:
    retrieved = [
        {"document_id": 1, "chunk_index": 0},
        {"document_id": 9, "chunk_index": 2},
    ]
    hit, rank = match_hit(retrieved, [{"document_id": 9}])
    assert hit is True
    assert rank == 2


def test_match_hit_chunk_level() -> None:
    retrieved = [
        {"document_id": 9, "chunk_index": 0},
        {"document_id": 9, "chunk_index": 2},
    ]
    hit, rank = match_hit(retrieved, [{"document_id": 9, "chunk_index": 2}])
    assert hit is True
    assert rank == 2
    miss, _ = match_hit(retrieved, [{"document_id": 9, "chunk_index": 5}])
    assert miss is False


def test_match_hit_miss() -> None:
    hit, rank = match_hit(
        [{"document_id": 1, "chunk_index": 0}],
        [{"document_id": 99}],
    )
    assert hit is False
    assert rank is None


def test_aggregate_hit_mrr() -> None:
    hit_at_k, mrr = aggregate_retrieval_metrics(
        [
            (True, 1),
            (True, 2),
            (False, None),
        ]
    )
    assert abs(hit_at_k - (2 / 3)) < 1e-9
    assert abs(mrr - ((1.0 + 0.5 + 0.0) / 3)) < 1e-9


def test_aggregate_empty() -> None:
    assert aggregate_retrieval_metrics([]) == (0.0, 0.0)
