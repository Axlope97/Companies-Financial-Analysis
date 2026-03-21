from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.config import MARTS_DIR
from src.core.storage import write_dataframe_csv


STATEMENT_TYPES = (
    "income_statement",
    "balance_sheet",
    "cash_flow_statement",
)

LONG_COLUMNS = [
    "record_id",
    "document_id",
    "company_id",
    "company_name",
    "fiscal_year",
    "fiscal_period",
    "statement_type",
    "metric_code",
    "metric_name",
    "reported_label",
    "normalized_value",
    "currency",
    "source_file",
    "source_page",
    "confidence_score",
]

PIVOT_INDEX_COLUMNS = [
    "company_id",
    "company_name",
    "fiscal_year",
    "fiscal_period",
    "currency",
]


def export_financial_statement_marts(
    reported_financials: pd.DataFrame,
    output_dir: Path = MARTS_DIR,
) -> dict[str, Path]:
    statement_facts = prepare_statement_facts(reported_financials)
    income_statement = pivot_statement(statement_facts, "income_statement")
    balance_sheet = pivot_statement(statement_facts, "balance_sheet")
    cash_flow_statement = pivot_statement(statement_facts, "cash_flow_statement")

    return {
        "fact_financial_statements": write_dataframe_csv(
            statement_facts,
            output_dir / "fact_financial_statements.csv",
        ),
        "fact_income_statement": write_dataframe_csv(
            income_statement,
            output_dir / "fact_income_statement.csv",
        ),
        "fact_balance_sheet": write_dataframe_csv(
            balance_sheet,
            output_dir / "fact_balance_sheet.csv",
        ),
        "fact_cash_flow_statement": write_dataframe_csv(
            cash_flow_statement,
            output_dir / "fact_cash_flow_statement.csv",
        ),
    }


def prepare_statement_facts(reported_financials: pd.DataFrame) -> pd.DataFrame:
    available_columns = [column for column in LONG_COLUMNS if column in reported_financials.columns]
    if reported_financials.empty:
        return pd.DataFrame(columns=available_columns)

    filtered = reported_financials.loc[
        reported_financials["statement_type"].isin(STATEMENT_TYPES),
        available_columns,
    ].copy()

    if filtered.empty:
        return filtered

    for required in ("fiscal_year", "source_page", "confidence_score", "normalized_value"):
        if required in filtered.columns:
            filtered[required] = pd.to_numeric(filtered[required], errors="coerce")

    dedupe_keys = [column for column in ("company_id", "fiscal_year", "statement_type", "metric_code") if column in filtered.columns]
    sort_columns = [column for column in ("company_id", "fiscal_year", "statement_type", "metric_code") if column in filtered.columns]
    ascending = [True] * len(sort_columns)
    if "confidence_score" in filtered.columns:
        sort_columns.append("confidence_score")
        ascending.append(False)
    if "source_page" in filtered.columns:
        sort_columns.append("source_page")
        ascending.append(True)

    filtered = filtered.sort_values(sort_columns, ascending=ascending).drop_duplicates(dedupe_keys, keep="first")
    return filtered.sort_values(
        [column for column in ("company_id", "fiscal_year", "statement_type", "metric_code") if column in filtered.columns]
    ).reset_index(drop=True)


def pivot_statement(statement_facts: pd.DataFrame, statement_type: str) -> pd.DataFrame:
    statement_df = statement_facts.loc[statement_facts["statement_type"] == statement_type].copy()
    if statement_df.empty:
        return pd.DataFrame(columns=PIVOT_INDEX_COLUMNS)

    pivot = (
        statement_df.pivot_table(
            index=[column for column in PIVOT_INDEX_COLUMNS if column in statement_df.columns],
            columns="metric_code",
            values="normalized_value",
            aggfunc="first",
        )
        .reset_index()
    )
    pivot.columns.name = None
    metric_columns = sorted(column for column in pivot.columns if column not in PIVOT_INDEX_COLUMNS)
    return pivot[[*PIVOT_INDEX_COLUMNS, *metric_columns]]
