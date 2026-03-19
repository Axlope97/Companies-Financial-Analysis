from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import STAGING_DIR
from src.core.storage import write_dataframe_csv


def compute_market_metrics(market_prices: pd.DataFrame, output_dir: Path = STAGING_DIR) -> pd.DataFrame:
    if market_prices.empty:
        df = pd.DataFrame()
        write_dataframe_csv(df, output_dir / "market_metrics.csv")
        return df

    df = market_prices.copy()
    df["trading_date"] = pd.to_datetime(df["trading_date"])
    price_column = "adjusted_close" if "adjusted_close" in df.columns else "close"
    df = df.sort_values(["ticker", "trading_date"])

    for window in [50, 100, 200, 500, 1000]:
        df[f"moving_average_{window}"] = df.groupby("ticker")[price_column].transform(
            lambda series: series.rolling(window=window, min_periods=1).mean()
        )

    for label, periods in [("1m", 21), ("3m", 63), ("6m", 126), ("1y", 252), ("3y", 756), ("5y", 1260)]:
        df[f"return_{label}"] = df.groupby("ticker")[price_column].transform(lambda s: s.pct_change(periods=periods))

    for label, window in [("30d", 30), ("90d", 90)]:
        df[f"volatility_{label}"] = df.groupby("ticker")[price_column].transform(
            lambda series: series.pct_change().rolling(window=window, min_periods=5).std() * (252**0.5)
        )

    df["high_52w"] = df.groupby("ticker")[price_column].transform(lambda s: s.rolling(window=252, min_periods=1).max())
    df["low_52w"] = df.groupby("ticker")[price_column].transform(lambda s: s.rolling(window=252, min_periods=1).min())

    write_dataframe_csv(df, output_dir / "market_metrics.csv")
    return df
