from src.ingestion.manifest import _infer_fiscal_year


def test_infer_fiscal_year():
    assert _infer_fiscal_year("BEH_2024") == 2024
