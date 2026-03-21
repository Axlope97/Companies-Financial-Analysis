from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import MARTS_DIR
from src.core.storage import write_dataframe_csv


def export_powerbi_marts(
    canonical_records: pd.DataFrame,
    derived_metrics: pd.DataFrame,
    company_profiles: pd.DataFrame,
    market_prices: pd.DataFrame,
    market_metrics: pd.DataFrame,
    macro_rates: pd.DataFrame,
    fx_rates: pd.DataFrame,
    peer_multiples: pd.DataFrame,
    observed_valuation_metrics: pd.DataFrame,
    dcf_scenarios: pd.DataFrame,
    multiple_valuations: pd.DataFrame,
    target_prices: pd.DataFrame,
    output_dir: Path = MARTS_DIR,
) -> dict[str, Path]:
    return {
        "fact_reported_financials": write_dataframe_csv(canonical_records, output_dir / "fact_reported_financials.csv"),
        "fact_derived_financials": write_dataframe_csv(derived_metrics, output_dir / "fact_derived_financials.csv"),
        "dim_company": write_dataframe_csv(company_profiles, output_dir / "dim_company.csv"),
        "fact_market_prices": write_dataframe_csv(market_prices, output_dir / "fact_market_prices.csv"),
        "fact_market_metrics": write_dataframe_csv(market_metrics, output_dir / "fact_market_metrics.csv"),
        "fact_macro_rates": write_dataframe_csv(macro_rates, output_dir / "fact_macro_rates.csv"),
        "fact_fx_rates": write_dataframe_csv(fx_rates, output_dir / "fact_fx_rates.csv"),
        "fact_peer_multiples": write_dataframe_csv(peer_multiples, output_dir / "fact_peer_multiples.csv"),
        "fact_observed_valuation_metrics": write_dataframe_csv(
            observed_valuation_metrics, output_dir / "fact_observed_valuation_metrics.csv"
        ),
        "fact_dcf_scenarios": write_dataframe_csv(dcf_scenarios, output_dir / "fact_dcf_scenarios.csv"),
        "fact_multiple_valuations": write_dataframe_csv(
            multiple_valuations, output_dir / "fact_multiple_valuations.csv"
        ),
        "fact_target_prices": write_dataframe_csv(target_prices, output_dir / "fact_target_prices.csv"),
    }
