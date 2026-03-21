from __future__ import annotations

from dataclasses import asdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.agents.profiles import build_statement_agent_profiles
from src.core.config import STAGING_DIR
from src.core.storage import write_dataframe_csv
from src.core.storage import write_json
from src.export.statements import prepare_statement_facts
from src.mcp.profiles import build_statement_mcp_profiles
from src.skills.catalog import build_statement_skill_catalog


METRIC_FAMILY_RULES = {
    "depreciation_amortization": {
        "family_code": "depreciation_amortization",
        "family_name": "Depreciation and Amortization",
        "aggregate_metrics": ("depreciation_amortization",),
        "component_metrics": ("depreciation", "amortization"),
    }
}


@dataclass(frozen=True)
class AgentRunResult:
    outputs: dict[str, Path]
    summary: dict[str, Any]


def run_statement_agent_workflow(
    reported_financials: pd.DataFrame,
    output_dir: Path = STAGING_DIR,
) -> AgentRunResult:
    statement_facts = prepare_statement_facts(reported_financials)
    section_index = _run_document_locator_agent(statement_facts)
    metric_mapping = _run_line_item_mapper_agent(statement_facts)
    reconciliation = _run_reconciliation_agent(metric_mapping)
    summary = _build_run_summary(statement_facts, section_index, metric_mapping, reconciliation)

    outputs = {
        "statement_section_index": write_dataframe_csv(
            section_index,
            output_dir / "statement_section_index.csv",
        ),
        "statement_metric_mapping": write_dataframe_csv(
            metric_mapping,
            output_dir / "statement_metric_mapping.csv",
        ),
        "statement_metric_reconciliation": write_dataframe_csv(
            reconciliation,
            output_dir / "statement_metric_reconciliation.csv",
        ),
        "statement_agent_summary": write_json(
            output_dir / "statement_agent_summary.json",
            summary,
        ),
    }
    return AgentRunResult(outputs=outputs, summary=summary)


def _run_document_locator_agent(statement_facts: pd.DataFrame) -> pd.DataFrame:
    if statement_facts.empty:
        return pd.DataFrame(
            columns=[
                "agent_id",
                "company_id",
                "company_name",
                "document_id",
                "fiscal_year",
                "statement_type",
                "start_page",
                "end_page",
                "metric_count",
                "avg_confidence_score",
            ]
        )

    grouped = (
        statement_facts.groupby(
            ["company_id", "company_name", "document_id", "fiscal_year", "statement_type"],
            dropna=False,
        )
        .agg(
            start_page=("source_page", "min"),
            end_page=("source_page", "max"),
            metric_count=("metric_code", "nunique"),
            avg_confidence_score=("confidence_score", "mean"),
        )
        .reset_index()
    )
    grouped.insert(0, "agent_id", "document_locator")
    return grouped.sort_values(["company_id", "fiscal_year", "statement_type"]).reset_index(drop=True)


def _run_line_item_mapper_agent(statement_facts: pd.DataFrame) -> pd.DataFrame:
    if statement_facts.empty:
        return pd.DataFrame(
            columns=[
                "agent_id",
                "company_id",
                "company_name",
                "fiscal_year",
                "statement_type",
                "metric_code",
                "metric_family_code",
                "metric_family_name",
                "family_role",
                "comparable_metric_code",
            ]
        )

    mapping = statement_facts.copy()
    mapping.insert(0, "agent_id", "line_item_mapper")
    mapping["metric_family_code"] = mapping["metric_code"]
    mapping["metric_family_name"] = mapping["metric_name"]
    mapping["family_role"] = "direct"
    mapping["comparable_metric_code"] = mapping["metric_code"]

    for family in METRIC_FAMILY_RULES.values():
        aggregate_metrics = set(family["aggregate_metrics"])
        component_metrics = set(family["component_metrics"])
        aggregate_mask = mapping["metric_code"].isin(aggregate_metrics)
        component_mask = mapping["metric_code"].isin(component_metrics)
        family_mask = aggregate_mask | component_mask
        mapping.loc[family_mask, "metric_family_code"] = family["family_code"]
        mapping.loc[family_mask, "metric_family_name"] = family["family_name"]
        mapping.loc[aggregate_mask, "family_role"] = "aggregate"
        mapping.loc[component_mask, "family_role"] = "component"
        mapping.loc[family_mask, "comparable_metric_code"] = family["family_code"]

    ordered_columns = [
        "agent_id",
        "company_id",
        "company_name",
        "document_id",
        "fiscal_year",
        "fiscal_period",
        "statement_type",
        "metric_code",
        "metric_name",
        "metric_family_code",
        "metric_family_name",
        "family_role",
        "comparable_metric_code",
        "normalized_value",
        "currency",
        "reported_label",
        "source_file",
        "source_page",
        "confidence_score",
    ]
    available_columns = [column for column in ordered_columns if column in mapping.columns]
    return mapping[available_columns].sort_values(
        ["company_id", "fiscal_year", "statement_type", "metric_family_code", "metric_code"]
    ).reset_index(drop=True)


def _run_reconciliation_agent(metric_mapping: pd.DataFrame) -> pd.DataFrame:
    if metric_mapping.empty:
        return pd.DataFrame(
            columns=[
                "agent_id",
                "company_id",
                "company_name",
                "fiscal_year",
                "metric_family_code",
                "resolution_status",
                "comparable_metric_code",
                "comparable_value",
                "currency",
                "source_strategy",
            ]
        )

    reconciliation_rows: list[dict[str, Any]] = []
    grouped = metric_mapping.groupby(["company_id", "company_name", "fiscal_year", "metric_family_code"], dropna=False)
    for (company_id, company_name, fiscal_year, family_code), frame in grouped:
        if family_code not in METRIC_FAMILY_RULES:
            reconciliation_rows.append(
                {
                    "agent_id": "reconciliation_reviewer",
                    "company_id": company_id,
                    "company_name": company_name,
                    "fiscal_year": fiscal_year,
                    "metric_family_code": family_code,
                    "metric_family_name": frame["metric_family_name"].iloc[0],
                    "resolution_status": "direct_metric",
                    "comparable_metric_code": frame["comparable_metric_code"].iloc[0],
                    "comparable_value": frame["normalized_value"].iloc[0],
                    "currency": frame["currency"].iloc[0],
                    "source_strategy": "reported_direct",
                    "reported_metrics": ",".join(sorted(frame["metric_code"].unique())),
                }
            )
            continue

        family_rule = METRIC_FAMILY_RULES[family_code]
        aggregate_rows = frame.loc[frame["family_role"] == "aggregate"]
        component_rows = frame.loc[frame["family_role"] == "component"]
        component_values = component_rows.groupby("metric_code")["normalized_value"].first()
        component_metrics = set(family_rule["component_metrics"])
        complete_components = component_metrics.issubset(set(component_values.index))

        comparable_value = None
        resolution_status = "missing"
        source_strategy = "missing"

        if not aggregate_rows.empty:
            comparable_value = aggregate_rows["normalized_value"].iloc[0]
            resolution_status = "aggregate_present"
            source_strategy = "reported_aggregate"
        elif complete_components:
            comparable_value = sum(component_values[metric] for metric in family_rule["component_metrics"])
            resolution_status = "components_complete"
            source_strategy = "summed_components"
        elif not component_rows.empty:
            resolution_status = "components_partial"
            source_strategy = "insufficient_components"

        reconciliation_rows.append(
            {
                "agent_id": "reconciliation_reviewer",
                "company_id": company_id,
                "company_name": company_name,
                "fiscal_year": fiscal_year,
                "metric_family_code": family_code,
                "metric_family_name": family_rule["family_name"],
                "resolution_status": resolution_status,
                "comparable_metric_code": family_rule["family_code"],
                "comparable_value": comparable_value,
                "currency": frame["currency"].iloc[0],
                "source_strategy": source_strategy,
                "reported_metrics": ",".join(sorted(frame["metric_code"].unique())),
            }
        )

    return pd.DataFrame(reconciliation_rows).sort_values(
        ["company_id", "fiscal_year", "metric_family_code"]
    ).reset_index(drop=True)


def _build_run_summary(
    statement_facts: pd.DataFrame,
    section_index: pd.DataFrame,
    metric_mapping: pd.DataFrame,
    reconciliation: pd.DataFrame,
) -> dict[str, Any]:
    agent_profiles = build_statement_agent_profiles()
    skill_catalog = build_statement_skill_catalog()
    mcp_profiles = build_statement_mcp_profiles()
    resolution_counts = (
        reconciliation["resolution_status"].value_counts(dropna=False).to_dict() if not reconciliation.empty else {}
    )
    return {
        "workflow": "statement_multi_agent_workflow",
        "agents": [asdict(profile) for profile in agent_profiles.values()],
        "skills": [asdict(skill) for skill in skill_catalog.values()],
        "mcp_profiles": [asdict(profile) for profile in mcp_profiles.values()],
        "facts_rows": len(statement_facts),
        "documents_indexed": len(section_index),
        "mapped_rows": len(metric_mapping),
        "reconciliation_rows": len(reconciliation),
        "resolution_counts": resolution_counts,
    }
