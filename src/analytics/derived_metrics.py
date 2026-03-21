from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import STAGING_DIR
from src.core.models import CanonicalFinancialRecord
from src.core.storage import write_dataframe_csv
from src.core.storage import write_json


def compute_derived_metrics(
    canonical_records: list[CanonicalFinancialRecord],
    output_dir: Path = STAGING_DIR,
) -> pd.DataFrame:
    if not canonical_records:
        df = pd.DataFrame()
        write_dataframe_csv(df, output_dir / "derived_financial_metrics.csv")
        return df

    rows = [
        {
            "company_id": record.company_id,
            "company_name": record.company_name,
            "fiscal_year": record.fiscal_year,
            "metric_code": record.metric_code,
            "value": float(record.normalized_value),
            "currency": record.currency,
        }
        for record in canonical_records
    ]
    df = pd.DataFrame(rows)
    pivot = df.pivot_table(
        index=["company_id", "company_name", "fiscal_year"],
        columns="metric_code",
        values="value",
        aggfunc="first",
    ).reset_index()
    pivot = pivot.sort_values(["company_id", "fiscal_year"])

    def safe_div(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
        return numerator.div(denominator.where(denominator != 0))

    if "revenue" in pivot:
        pivot["revenue_growth"] = pivot.groupby("company_id")["revenue"].pct_change(fill_method=None)
    if {"gross_profit", "revenue"}.issubset(pivot.columns):
        pivot["gross_margin"] = safe_div(pivot["gross_profit"], pivot["revenue"])
    if {"operating_income", "revenue"}.issubset(pivot.columns):
        pivot["operating_margin"] = safe_div(pivot["operating_income"], pivot["revenue"])
    if {"net_income", "revenue"}.issubset(pivot.columns):
        pivot["net_margin"] = safe_div(pivot["net_income"], pivot["revenue"])
    if {"total_assets", "net_income"}.issubset(pivot.columns):
        pivot["roa"] = safe_div(pivot["net_income"], pivot["total_assets"])
    if {"shareholders_equity", "net_income"}.issubset(pivot.columns):
        pivot["roe"] = safe_div(pivot["net_income"], pivot["shareholders_equity"])
    if {"total_current_assets", "total_current_liabilities"}.issubset(pivot.columns):
        pivot["current_ratio"] = safe_div(pivot["total_current_assets"], pivot["total_current_liabilities"])
    if {"cash_and_equivalents", "total_current_liabilities"}.issubset(pivot.columns):
        pivot["cash_ratio"] = safe_div(pivot["cash_and_equivalents"], pivot["total_current_liabilities"])
    if {"long_term_debt", "short_term_debt"}.issubset(pivot.columns):
        pivot["total_debt"] = pivot["long_term_debt"].fillna(0) + pivot["short_term_debt"].fillna(0)
    elif "long_term_debt" in pivot.columns:
        pivot["total_debt"] = pivot["long_term_debt"]
    elif "short_term_debt" in pivot.columns:
        pivot["total_debt"] = pivot["short_term_debt"]
    if {"total_debt", "cash_and_equivalents"}.issubset(pivot.columns):
        pivot["net_debt"] = pivot["total_debt"] - pivot["cash_and_equivalents"]
    if {"accounts_receivable", "inventory", "other_current_assets", "accounts_payable", "other_current_liabilities"}.issubset(
        pivot.columns
    ):
        pivot["net_working_capital"] = (
            pivot["accounts_receivable"].fillna(0)
            + pivot["inventory"].fillna(0)
            + pivot["other_current_assets"].fillna(0)
            - pivot["accounts_payable"].fillna(0)
            - pivot["other_current_liabilities"].fillna(0)
        )
        pivot["delta_nwc"] = pivot.groupby("company_id")["net_working_capital"].diff()
    if {"operating_income", "tax_provision", "income_before_tax"}.issubset(pivot.columns):
        pivot["tax_rate"] = safe_div(pivot["tax_provision"], pivot["income_before_tax"]).clip(lower=0, upper=1)
        pivot["nopat"] = pivot["operating_income"] * (1 - pivot["tax_rate"].fillna(0.21))
    if {"operating_cash_flow", "capital_expenditures"}.issubset(pivot.columns):
        pivot["free_cash_flow_simple"] = pivot["operating_cash_flow"] - pivot["capital_expenditures"].abs()
        if "revenue" in pivot.columns:
            pivot["fcf_margin"] = safe_div(pivot["free_cash_flow_simple"], pivot["revenue"])
        if "net_income" in pivot.columns:
            pivot["cash_conversion"] = safe_div(pivot["operating_cash_flow"], pivot["net_income"])
    if {"capital_expenditures", "revenue"}.issubset(pivot.columns):
        pivot["capex_intensity"] = safe_div(pivot["capital_expenditures"].abs(), pivot["revenue"])
    if {"goodwill", "intangible_assets", "total_assets"}.issubset(pivot.columns):
        pivot["intangibles_ratio"] = safe_div(
            pivot["goodwill"].fillna(0) + pivot["intangible_assets"].fillna(0),
            pivot["total_assets"],
        )

    write_dataframe_csv(pivot, output_dir / "derived_financial_metrics.csv")
    write_json(output_dir / "derived_financial_metrics.json", pivot.fillna("").to_dict(orient="records"))
    return pivot
