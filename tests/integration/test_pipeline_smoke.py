from pathlib import Path

from src.analytics.derived_metrics import compute_derived_metrics
from src.ingestion.manifest import build_manifest_index
from src.normalization.mapper import normalize_records


def test_pipeline_smoke():
    manifests = build_manifest_index(Path("data/inbound"))
    assert manifests
    canonical = normalize_records([], manifests)
    derived = compute_derived_metrics(canonical)
    assert derived is not None
