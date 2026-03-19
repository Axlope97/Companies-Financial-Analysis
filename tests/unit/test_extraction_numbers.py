from decimal import Decimal

from src.extraction.pdf_extract import _extract_numbers


def test_extract_numbers_parses_parentheses():
    values = _extract_numbers("Cost of sales (72,637,100) (71,584,678)")
    assert values == [Decimal("-72637100"), Decimal("-71584678")]
