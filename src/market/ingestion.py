from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import MANIFESTS_DIR
from src.core.config import RAW_DIR
from src.core.models import DocumentManifest
from src.core.pipeline_cache import collection_signature
from src.core.pipeline_cache import path_signature
from src.core.pipeline_cache import stage_is_current
from src.core.pipeline_cache import update_stage_state
from src.core.storage import ensure_directory
from src.core.storage import read_csv_if_exists
from src.core.storage import read_json
from src.core.storage import write_dataframe_csv


EXTERNAL_DIR = Path("data/inbound_external")


def enrich_external_data(external_dir: Path = EXTERNAL_DIR, output_dir: Path = RAW_DIR / "external") -> dict[str, Path]:
    ensure_directory(output_dir)

    output_paths = [
        output_dir / "company_profiles.csv",
        output_dir / "market_prices.csv",
        output_dir / "macro_rates.csv",
        output_dir / "peer_multiples.csv",
        output_dir / "fx_rates.csv",
        output_dir / "observed_valuation_metrics.csv",
    ]
    input_state = {
        "company_profiles": path_signature(external_dir / "company_profiles" / "company_profiles.csv"),
        "market_price_files": collection_signature(list((external_dir / "market_prices").glob("*.csv"))),
        "macro_rates": path_signature(external_dir / "macro_rates" / "macro_rates.csv"),
        "peer_multiples": path_signature(external_dir / "peer_multiples" / "peer_multiples.csv"),
        "fx_rates": path_signature(external_dir / "fx_rates" / "fx_rates.csv"),
        "observed_valuation_metrics": path_signature(
            external_dir / "observed_valuation_metrics" / "observed_valuation_metrics.csv"
        ),
        "manifest_index": path_signature(MANIFESTS_DIR / "document_manifest_index.json"),
    }
    if stage_is_current("enrich_external_data", input_state, output_paths):
        return {
            "company_profiles": output_paths[0],
            "market_prices": output_paths[1],
            "macro_rates": output_paths[2],
            "peer_multiples": output_paths[3],
            "fx_rates": output_paths[4],
            "observed_valuation_metrics": output_paths[5],
        }

    company_profiles = _load_company_profiles(external_dir / "company_profiles" / "company_profiles.csv")
    inferred_profiles = _infer_company_profiles(MANIFESTS_DIR / "document_manifest_index.json")
    company_profiles = _merge_company_profiles(company_profiles, inferred_profiles)
    market_prices = _load_market_prices(external_dir / "market_prices")
    macro_rates = _load_macro_rates(external_dir / "macro_rates" / "macro_rates.csv")
    peer_multiples = _load_peer_multiples(external_dir / "peer_multiples" / "peer_multiples.csv")
    fx_rates = _load_fx_rates(external_dir / "fx_rates" / "fx_rates.csv")
    observed_valuation_metrics = _load_observed_valuation_metrics(
        external_dir / "observed_valuation_metrics" / "observed_valuation_metrics.csv"
    )

    outputs = {
        "company_profiles": write_dataframe_csv(company_profiles, output_dir / "company_profiles.csv"),
        "market_prices": write_dataframe_csv(market_prices, output_dir / "market_prices.csv"),
        "macro_rates": write_dataframe_csv(macro_rates, output_dir / "macro_rates.csv"),
        "peer_multiples": write_dataframe_csv(peer_multiples, output_dir / "peer_multiples.csv"),
        "fx_rates": write_dataframe_csv(fx_rates, output_dir / "fx_rates.csv"),
        "observed_valuation_metrics": write_dataframe_csv(
            observed_valuation_metrics, output_dir / "observed_valuation_metrics.csv"
        ),
    }
    update_stage_state("enrich_external_data", input_state, list(outputs.values()))
    return outputs


def _load_company_profiles(path: Path) -> pd.DataFrame:
    df = read_csv_if_exists(path)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "company_id",
                "company_name",
                "ticker",
                "exchange",
                "isin",
                "sector",
                "industry",
                "domicile_country",
                "reporting_currency",
                "quote_currency",
                "benchmark_ticker",
                "fiscal_year_end_month",
                "active",
            ]
        )
    return df


def _infer_company_profiles(manifest_index_path: Path) -> pd.DataFrame:
    if not manifest_index_path.exists():
        return _empty_company_profiles()
    payload = read_json(manifest_index_path)
    manifests = [DocumentManifest.model_validate(item) for item in payload]
    rows = []
    for company_id, group in pd.DataFrame([manifest.model_dump(mode="json") for manifest in manifests]).groupby("company_id"):
        group = group.sort_values("fiscal_year")
        latest = group.tail(1).iloc[0]
        currencies = [currency for currency in group["currency"].tolist() if currency and currency != "UNK"]
        reporting_currency = currencies[-1] if currencies else "UNK"
        rows.append(
            {
                "company_id": company_id,
                "company_name": latest["company_name"],
                "ticker": None,
                "exchange": None,
                "isin": None,
                "sector": None,
                "industry": None,
                "domicile_country": None,
                "reporting_currency": reporting_currency,
                "quote_currency": reporting_currency if reporting_currency != "UNK" else None,
                "benchmark_ticker": None,
                "fiscal_year_end_month": 12,
                "active": True,
            }
        )
    if not rows:
        return _empty_company_profiles()
    return pd.DataFrame(rows)


def _merge_company_profiles(explicit_profiles: pd.DataFrame, inferred_profiles: pd.DataFrame) -> pd.DataFrame:
    if inferred_profiles.empty:
        return explicit_profiles if not explicit_profiles.empty else _empty_company_profiles()
    if explicit_profiles.empty:
        return inferred_profiles

    inferred = inferred_profiles.set_index("company_id")
    explicit = explicit_profiles.set_index("company_id")
    merged = inferred.combine_first(explicit)
    for company_id in explicit.index:
        for column in explicit.columns:
            explicit_value = explicit.at[company_id, column] if column in explicit.columns else None
            if pd.notna(explicit_value) and explicit_value != "":
                merged.at[company_id, column] = explicit_value
    merged = merged.reset_index()
    bool_columns = ["active"]
    for column in bool_columns:
        if column in merged.columns:
            merged[column] = merged[column].fillna(True)
    return merged[_empty_company_profiles().columns]


def _empty_company_profiles() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "company_id",
            "company_name",
            "ticker",
            "exchange",
            "isin",
            "sector",
            "industry",
            "domicile_country",
            "reporting_currency",
            "quote_currency",
            "benchmark_ticker",
            "fiscal_year_end_month",
            "active",
        ]
    )


def _load_macro_rates(path: Path) -> pd.DataFrame:
    df = read_csv_if_exists(path)
    if df.empty:
        return pd.DataFrame(columns=["rate_id", "country", "region", "as_of_date", "rate_type", "value", "currency", "tenor", "source"])
    return df


def _load_peer_multiples(path: Path) -> pd.DataFrame:
    df = read_csv_if_exists(path)
    if df.empty:
        return pd.DataFrame(columns=["peer_ticker", "sector", "industry", "as_of_date", "pe", "pb", "pfcf", "ev_ebitda", "ev_ebit", "ev_revenue", "ev_fcf", "source"])
    return df


def _load_fx_rates(path: Path) -> pd.DataFrame:
    df = read_csv_if_exists(path)
    if df.empty:
        return pd.DataFrame(columns=["as_of_date", "base_currency", "quote_currency", "rate", "source"])
    return df


def _load_market_prices(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["trading_date", "open", "high", "low", "close", "adjusted_close", "volume", "ticker"])
    frames: list[pd.DataFrame] = []
    for csv_path in sorted(path.glob("*.csv")):
        if csv_path.name.lower() == "readme.md":
            continue
        df = pd.read_csv(csv_path)
        if "ticker" not in df.columns:
            df["ticker"] = csv_path.stem.upper()
        frames.append(df)
    if frames:
        return pd.concat(frames, ignore_index=True)
    return pd.DataFrame(columns=["trading_date", "open", "high", "low", "close", "adjusted_close", "volume", "ticker"])


def _load_observed_valuation_metrics(path: Path) -> pd.DataFrame:
    df = read_csv_if_exists(path)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "company_id",
                "ticker",
                "as_of_date",
                "current_price_quote",
                "market_cap_quote",
                "enterprise_value_quote",
                "pe_observed",
                "pb_observed",
                "pfcf_observed",
                "ev_ebitda_observed",
                "ev_ebit_observed",
                "ev_revenue_observed",
                "ev_fcf_observed",
                "source",
            ]
        )
    return df
