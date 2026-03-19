from src.core.taxonomy import load_taxonomy


def test_reported_taxonomy_contains_revenue():
    metrics = load_taxonomy("reported_fundamental")
    assert any(metric.metric_code == "revenue" for metric in metrics)
