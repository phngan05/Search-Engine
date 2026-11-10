from evaluation.evaluate import metrics, percentile


def test_fixed_denominator_and_partial_recall():
    result = metrics(["a", "b"], {"a", "c"}, k=10)
    assert result["precision_at_k"] == .1
    assert result["recall_at_k"] is None
    assert result["mrr_at_k"] == 1
    assert metrics(["b", "a", "a"], {"a", "c"}, k=10, complete=True)["recall_at_k"] == .5
    assert metrics([], set(), complete=True)["recall_at_k"] is None


def test_latency_nearest_rank():
    assert percentile(list(range(1, 101)), .95) == 95
