from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import RAW_DIR
from src.core.storage import ensure_directory
from src.core.storage import read_csv_if_exists
from src.core.storage import write_dataframe_csv


EXTERNAL_DIR = Path("data/inbound_external")


def enrich_external_data(external_dir: Path = EXTERNAL_DIR, output_dir: Path = RAW_DIR / "external") -> dict[str, Path]:
    ensure_directory(output_dir)

    company_profiles = _load_company_profiles(external_dir / "company_profiles" / "company_profiles.csv")
    market_prices = _load_market_prices(external_dir / "market_prices")
    macro_rates = _load_macro_rates(external_dir / "macro_rates" / "macro_rates.csv")
    peer_multiples = _load_peer_multiples(external_dir / "peer_multiples" / "peer_multiples.csv")
    fx_rates = _load_fx_rates(external_dir / "fx_rates" / "fx_rates.csv")

    outputs = {
        "company_profiles": write_dataframe_csv(company_profiles, output_dir / "company_profiles.csv"),
        "market_prices": write_dataframe_csv(market_prices, output_dir / "market_prices.csv"),
        "macro_rates": write_dataframe_csv(macro_rates, output_dir / "macro_rates.csv"),
        "peer_multiples": write_dataframe_csv(peer_multiples, output_dir / "peer_multiples.csv"),
        "fx_rates": write_dataframe_csv(fx_rates, output_dir / "fx_rates.csv"),
    }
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
