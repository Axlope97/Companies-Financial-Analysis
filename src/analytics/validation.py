from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import QA_DIR
from src.core.storage import write_dataframe_csv


def validate_pipeline_outputs(
    canonical_records: pd.DataFrame,
    derived_metrics: pd.DataFrame,
    valuation_targets: pd.DataFrame,
    output_dir: Path = QA_DIR,
) -> pd.DataFrame:
    findings: list[dict[str, str]] = []

    if canonical_records.empty:
        findings.append({"severity": "error", "check": "canonical_records", "message": "No canonical records found."})
    else:
        required_metrics = {"revenue", "net_income", "total_assets", "operating_cash_flow"}
        present = set(canonical_records["metric_code"].unique())
        missing = sorted(required_metrics - present)
        for metric in missing:
            findings.append(
                {"severity": "warning", "check": "required_metric_missing", "message": f"Missing metric: {metric}"}
            )

    if not derived_metrics.empty and "current_ratio" in derived_metrics.columns:
        negative_ratios = derived_metrics[derived_metrics["current_ratio"] < 0]
        if not negative_ratios.empty:
            findings.append(
                {
                    "severity": "warning",
                    "check": "negative_current_ratio",
                    "message": f"Detected {len(negative_ratios)} rows with negative current ratio.",
                }
            )

    if not valuation_targets.empty and {"conservative_price", "base_price", "optimistic_price"}.issubset(valuation_targets.columns):
        invalid = valuation_targets[
            (valuation_targets["conservative_price"] > valuation_targets["base_price"])
            | (valuation_targets["base_price"] > valuation_targets["optimistic_price"])
        ]
        if not invalid.empty:
            findings.append(
                {
                    "severity": "warning",
                    "check": "valuation_ordering",
                    "message": f"Detected {len(invalid)} target ranges with inverted scenario ordering.",
                }
            )
    elif not valuation_targets.empty and {
        "conservative_price_quote",
        "base_price_quote",
        "optimistic_price_quote",
    }.issubset(valuation_targets.columns):
        invalid = valuation_targets[
            (valuation_targets["conservative_price_quote"] > valuation_targets["base_price_quote"])
            | (valuation_targets["base_price_quote"] > valuation_targets["optimistic_price_quote"])
        ]
        if not invalid.empty:
            findings.append(
                {
                    "severity": "warning",
                    "check": "valuation_ordering",
                    "message": f"Detected {len(invalid)} target ranges with inverted scenario ordering.",
                }
            )
        missing_fx = valuation_targets[
            (valuation_targets["reporting_currency"] != valuation_targets["quote_currency"])
            & (valuation_targets["fx_rate_reporting_to_quote"] == 1.0)
        ]
        if not missing_fx.empty:
            findings.append(
                {
                    "severity": "warning",
                    "check": "fx_rate_defaulted",
                    "message": f"Detected {len(missing_fx)} rows using default FX rate for currency conversion.",
                }
            )

    report = pd.DataFrame(findings if findings else [{"severity": "info", "check": "status", "message": "No findings."}])
    write_dataframe_csv(report, output_dir / "validation_report.csv")
    return report
