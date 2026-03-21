from decimal import Decimal
from pathlib import Path

import pandas as pd

from src.agents.profiles import build_statement_agent_profiles
from src.agents.statement_workflow import run_statement_agent_workflow


def test_statement_agent_profiles_are_consistent():
    profiles = build_statement_agent_profiles()
    assert {"document_locator", "line_item_mapper", "reconciliation_reviewer", "statement_exporter"} <= set(profiles)


def test_statement_agent_workflow_reconciles_complete_components():
    statement_facts = pd.DataFrame(
        [
            {
                "record_id": "dep-2024",
                "document_id": "beh_2024",
                "company_id": "beh",
                "company_name": "BEH",
                "fiscal_year": 2024,
                "fiscal_period": "FY",
                "statement_type": "cash_flow_statement",
                "metric_code": "depreciation",
                "metric_name": "Depreciation",
                "reported_label": "Depreciation",
                "normalized_value": Decimal("120"),
                "currency": "RMB",
                "source_file": "BEH/BEH_2024.pdf",
                "source_page": 140,
                "confidence_score": 0.9,
            },
            {
                "record_id": "amort-2024",
                "document_id": "beh_2024",
                "company_id": "beh",
                "company_name": "BEH",
                "fiscal_year": 2024,
                "fiscal_period": "FY",
                "statement_type": "cash_flow_statement",
                "metric_code": "amortization",
                "metric_name": "Amortization",
                "reported_label": "Amortization",
                "normalized_value": Decimal("30"),
                "currency": "RMB",
                "source_file": "BEH/BEH_2024.pdf",
                "source_page": 140,
                "confidence_score": 0.9,
            },
        ]
    )

    output_dir = Path("tests/.artifacts/statement_agents")
    result = run_statement_agent_workflow(statement_facts, output_dir=output_dir)
    summary = result.summary
    reconciliation = pd.read_csv(result.outputs["statement_metric_reconciliation"])
    family_row = reconciliation.loc[reconciliation["metric_family_code"] == "depreciation_amortization"].iloc[0]

    assert summary["facts_rows"] == 2
    assert family_row["resolution_status"] == "components_complete"
    assert family_row["source_strategy"] == "summed_components"
    assert family_row["comparable_value"] == 150
