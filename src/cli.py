from __future__ import annotations

from pathlib import Path

import pandas as pd
import typer

from src.analytics import compute_derived_metrics
from src.analytics import run_valuation
from src.analytics import validate_pipeline_outputs
from src.agents import run_statement_agent_workflow
from src.core.config import CANONICAL_DIR
from src.core.config import INBOUND_DIR
from src.core.config import MARTS_DIR
from src.core.config import RAW_DIR
from src.core.config import STAGING_DIR
from src.core.models import CanonicalFinancialRecord
from src.core.models import ExtractedRecord
from src.core.pipeline_cache import path_signature
from src.core.pipeline_cache import stage_is_current
from src.core.pipeline_cache import update_stage_state
from src.core.storage import read_csv_if_exists
from src.core.storage import read_json
from src.export import export_financial_statement_marts
from src.export import export_powerbi_marts
from src.extraction import extract_documents
from src.extraction import load_manifests
from src.ingestion import build_manifest_index
from src.ingestion import write_manifest_index
from src.market import enrich_external_data
from src.normalization import normalize_records


app = typer.Typer(
    help="Pipeline para ingestión, normalización, análisis y exportación de annual reports.",
    no_args_is_help=True,
)


def _pending_command(command_name: str) -> None:
    typer.echo(
        f"El comando '{command_name}' aún no está implementado. "
        "La estructura de la CLI ya está preparada para las siguientes fases del pipeline."
    )


@app.command()
def ingest(
    inbound_dir: Path = typer.Option(INBOUND_DIR, exists=True, file_okay=False, dir_okay=True),
    write_index: bool = typer.Option(True, help="Escribe manifiestos JSON por documento y un índice global."),
) -> None:
    """Descubre documentos de entrada y genera manifiestos estructurados."""
    manifests = build_manifest_index(inbound_dir=inbound_dir)

    if not manifests:
        typer.echo(f"No se encontraron documentos compatibles en: {inbound_dir}")
        raise typer.Exit(code=1)

    typer.echo(f"Documentos detectados: {len(manifests)}")
    for manifest in manifests:
        typer.echo(
            f"- {manifest.company_name} | {manifest.fiscal_year} | "
            f"{manifest.source_type} | {manifest.source_file}"
        )

    if write_index:
        index_path = write_manifest_index(manifests)
        typer.echo(f"Índice de manifiestos generado en: {index_path}")


@app.command()
def extract() -> None:
    """Punto de entrada para extracción documental."""
    manifest_index = RAW_DIR / "manifests" / "document_manifest_index.json"
    manifests = load_manifests(manifest_index)
    records = extract_documents(manifests)
    typer.echo(f"Registros extraídos: {len(records)}")


@app.command("normalize")
def normalize_command() -> None:
    """Punto de entrada para normalización a modelo canónico."""
    manifest_index = RAW_DIR / "manifests" / "document_manifest_index.json"
    extracted_index = RAW_DIR / "extracted" / "extracted_record_index.json"
    output_paths = [CANONICAL_DIR / "canonical_financial_records.json"]
    input_state = {
        "manifest_index": path_signature(manifest_index),
        "extracted_index": path_signature(extracted_index),
    }
    if stage_is_current("normalize_records", input_state, output_paths):
        existing = read_json(output_paths[0])
        typer.echo(f"Registros canónicos: {len(existing)} (sin cambios)")
        return
    manifests = load_manifests(manifest_index)
    extracted_payload = read_json(extracted_index)
    extracted_records = [ExtractedRecord.model_validate(item) for item in extracted_payload]
    canonical = normalize_records(extracted_records, manifests)
    update_stage_state("normalize_records", input_state, output_paths, {"rows": len(canonical)})
    typer.echo(f"Registros canónicos: {len(canonical)}")


@app.command("enrich-market")
def enrich_market() -> None:
    """Punto de entrada para enriquecimiento con datos externos de mercado."""
    outputs = enrich_external_data()
    typer.echo(f"Fuentes externas procesadas: {', '.join(outputs.keys())}")


@app.command("derive-metrics")
def derive_metrics() -> None:
    """Punto de entrada para cálculo de métricas derivadas."""
    canonical_path = CANONICAL_DIR / "canonical_financial_records.json"
    output_paths = [
        STAGING_DIR / "derived_financial_metrics.csv",
        STAGING_DIR / "derived_financial_metrics.json",
    ]
    input_state = {"canonical_records": path_signature(canonical_path)}
    if stage_is_current("compute_derived_metrics", input_state, output_paths):
        existing = read_csv_if_exists(output_paths[0])
        typer.echo(f"Filas de métricas derivadas: {len(existing)} (sin cambios)")
        return
    payload = read_json(canonical_path)
    records = [CanonicalFinancialRecord.model_validate(item) for item in payload]
    derived = compute_derived_metrics(records)
    update_stage_state("compute_derived_metrics", input_state, output_paths, {"rows": len(derived)})
    typer.echo(f"Filas de métricas derivadas: {len(derived)}")


@app.command("value")
def value_company() -> None:
    """Punto de entrada para valoración DCF y por múltiplos."""
    derived_path = STAGING_DIR / "derived_financial_metrics.csv"
    company_profiles_path = RAW_DIR / "external" / "company_profiles.csv"
    market_prices_path = RAW_DIR / "external" / "market_prices.csv"
    macro_rates_path = RAW_DIR / "external" / "macro_rates.csv"
    fx_rates_path = RAW_DIR / "external" / "fx_rates.csv"
    peer_multiples_path = RAW_DIR / "external" / "peer_multiples.csv"
    observed_metrics_path = RAW_DIR / "external" / "observed_valuation_metrics.csv"
    output_paths = [
        CANONICAL_DIR / "dcf_scenarios.csv",
        CANONICAL_DIR / "multiple_valuations.csv",
        CANONICAL_DIR / "observed_valuation_metrics.csv",
        CANONICAL_DIR / "target_price_ranges.csv",
        CANONICAL_DIR / "valuation_assumptions.json",
    ]
    input_state = {
        "derived_financials": path_signature(derived_path),
        "company_profiles": path_signature(company_profiles_path),
        "market_prices": path_signature(market_prices_path),
        "macro_rates": path_signature(macro_rates_path),
        "fx_rates": path_signature(fx_rates_path),
        "peer_multiples": path_signature(peer_multiples_path),
        "observed_metrics": path_signature(observed_metrics_path),
    }
    if stage_is_current("run_valuation", input_state, output_paths):
        observed = read_csv_if_exists(CANONICAL_DIR / "observed_valuation_metrics.csv")
        dcf = read_csv_if_exists(CANONICAL_DIR / "dcf_scenarios.csv")
        multiples = read_csv_if_exists(CANONICAL_DIR / "multiple_valuations.csv")
        targets = read_csv_if_exists(CANONICAL_DIR / "target_price_ranges.csv")
        typer.echo(
            f"Valoraciones generadas: observed={len(observed)}, dcf={len(dcf)}, multiples={len(multiples)}, "
            f"targets={len(targets)} (sin cambios)"
        )
        return
    derived = pd.read_csv(derived_path)
    company_profiles = read_csv_if_exists(company_profiles_path)
    market_prices = read_csv_if_exists(market_prices_path)
    macro_rates = read_csv_if_exists(macro_rates_path)
    fx_rates = read_csv_if_exists(fx_rates_path)
    peer_multiples = read_csv_if_exists(peer_multiples_path)
    observed_metrics = read_csv_if_exists(observed_metrics_path)
    outputs = run_valuation(
        derived,
        market_prices,
        macro_rates,
        peer_multiples,
        company_profiles,
        fx_rates,
        observed_metrics,
    )
    update_stage_state(
        "run_valuation",
        input_state,
        output_paths,
        {
            "observed_rows": len(outputs["observed"]),
            "dcf_rows": len(outputs["dcf"]),
            "multiple_rows": len(outputs["multiples"]),
            "target_rows": len(outputs["targets"]),
        },
    )
    typer.echo(
        f"Valoraciones generadas: observed={len(outputs['observed'])}, dcf={len(outputs['dcf'])}, multiples={len(outputs['multiples'])}, "
        f"targets={len(outputs['targets'])}"
    )


@app.command()
def validate() -> None:
    """Punto de entrada para validaciones de calidad y trazabilidad."""
    canonical = pd.read_json(CANONICAL_DIR / "canonical_financial_records.json")
    derived = pd.read_csv(STAGING_DIR / "derived_financial_metrics.csv")
    targets = pd.read_csv(CANONICAL_DIR / "target_price_ranges.csv")
    report = validate_pipeline_outputs(canonical, derived, targets)
    typer.echo(f"Validación completada: {len(report)} findings")


@app.command()
def export() -> None:
    """Punto de entrada para exportación a marts orientados a Power BI."""
    input_paths = {
        "canonical": CANONICAL_DIR / "canonical_financial_records.json",
        "derived": STAGING_DIR / "derived_financial_metrics.csv",
        "company_profiles": RAW_DIR / "external" / "company_profiles.csv",
        "market_prices": RAW_DIR / "external" / "market_prices.csv",
        "market_metrics": STAGING_DIR / "market_metrics.csv",
        "macro_rates": RAW_DIR / "external" / "macro_rates.csv",
        "fx_rates": RAW_DIR / "external" / "fx_rates.csv",
        "peer_multiples": RAW_DIR / "external" / "peer_multiples.csv",
        "observed": CANONICAL_DIR / "observed_valuation_metrics.csv",
        "dcf": CANONICAL_DIR / "dcf_scenarios.csv",
        "multiples": CANONICAL_DIR / "multiple_valuations.csv",
        "targets": CANONICAL_DIR / "target_price_ranges.csv",
    }
    output_paths = [
        MARTS_DIR / "fact_reported_financials.csv",
        MARTS_DIR / "fact_derived_financials.csv",
        MARTS_DIR / "dim_company.csv",
        MARTS_DIR / "fact_market_prices.csv",
        MARTS_DIR / "fact_market_metrics.csv",
        MARTS_DIR / "fact_macro_rates.csv",
        MARTS_DIR / "fact_fx_rates.csv",
        MARTS_DIR / "fact_peer_multiples.csv",
        MARTS_DIR / "fact_observed_valuation_metrics.csv",
        MARTS_DIR / "fact_dcf_scenarios.csv",
        MARTS_DIR / "fact_multiple_valuations.csv",
        MARTS_DIR / "fact_target_prices.csv",
    ]
    input_state = {name: path_signature(path) for name, path in input_paths.items()}
    if stage_is_current("export_powerbi_marts", input_state, output_paths):
        typer.echo(f"Marts exportados: {len(output_paths)} (sin cambios)")
        return
    canonical = pd.read_json(input_paths["canonical"])
    derived = pd.read_csv(input_paths["derived"])
    company_profiles = read_csv_if_exists(input_paths["company_profiles"])
    market_prices = read_csv_if_exists(input_paths["market_prices"])
    market_metrics = read_csv_if_exists(input_paths["market_metrics"])
    macro_rates = read_csv_if_exists(input_paths["macro_rates"])
    fx_rates = read_csv_if_exists(input_paths["fx_rates"])
    peer_multiples = read_csv_if_exists(input_paths["peer_multiples"])
    observed = read_csv_if_exists(input_paths["observed"])
    dcf = read_csv_if_exists(input_paths["dcf"])
    multiples = read_csv_if_exists(input_paths["multiples"])
    targets = read_csv_if_exists(input_paths["targets"])
    outputs = export_powerbi_marts(
        canonical,
        derived,
        company_profiles,
        market_prices,
        market_metrics,
        macro_rates,
        fx_rates,
        peer_multiples,
        observed,
        dcf,
        multiples,
        targets,
    )
    update_stage_state("export_powerbi_marts", input_state, output_paths, {"marts": len(outputs)})
    typer.echo(f"Marts exportados: {len(outputs)}")


@app.command("export-statements")
def export_statements() -> None:
    """Exporta solo los estados financieros consolidados a CSVs para Power BI."""
    input_paths = {
        "canonical": CANONICAL_DIR / "canonical_financial_records.json",
        "reported": MARTS_DIR / "fact_reported_financials.csv",
    }
    output_paths = [
        MARTS_DIR / "fact_financial_statements.csv",
        MARTS_DIR / "fact_income_statement.csv",
        MARTS_DIR / "fact_balance_sheet.csv",
        MARTS_DIR / "fact_cash_flow_statement.csv",
    ]
    input_state = {name: path_signature(path) for name, path in input_paths.items()}
    if stage_is_current("export_financial_statement_marts", input_state, output_paths):
        typer.echo(f"Estados financieros exportados: {len(output_paths)} (sin cambios)")
        return

    canonical_payload = read_json(input_paths["canonical"]) if input_paths["canonical"].exists() else []
    if canonical_payload:
        reported = pd.DataFrame(canonical_payload)
    else:
        reported = read_csv_if_exists(input_paths["reported"])

    outputs = export_financial_statement_marts(reported)
    update_stage_state(
        "export_financial_statement_marts",
        input_state,
        output_paths,
        {"exports": len(outputs), "rows": len(reported)},
    )
    typer.echo(f"Estados financieros exportados: {len(outputs)}")


@app.command("run-statement-agents")
def run_statement_agents() -> None:
    """Ejecuta la capa multiagente para localización, mapping y reconciliación de estados."""
    input_paths = {
        "canonical": CANONICAL_DIR / "canonical_financial_records.json",
        "statement_facts": MARTS_DIR / "fact_financial_statements.csv",
    }
    output_paths = [
        STAGING_DIR / "statement_section_index.csv",
        STAGING_DIR / "statement_metric_mapping.csv",
        STAGING_DIR / "statement_metric_reconciliation.csv",
        STAGING_DIR / "statement_agent_summary.json",
    ]
    input_state = {name: path_signature(path) for name, path in input_paths.items()}
    if stage_is_current("run_statement_agent_workflow", input_state, output_paths):
        typer.echo(f"Workflow multiagente ejecutado: {len(output_paths)} artefactos (sin cambios)")
        return

    statement_facts = read_csv_if_exists(input_paths["statement_facts"])
    if statement_facts.empty:
        canonical_payload = read_json(input_paths["canonical"]) if input_paths["canonical"].exists() else []
        statement_facts = pd.DataFrame(canonical_payload)

    result = run_statement_agent_workflow(statement_facts)
    update_stage_state(
        "run_statement_agent_workflow",
        input_state,
        output_paths,
        {
            "artifacts": len(result.outputs),
            "facts_rows": result.summary.get("facts_rows", 0),
            "reconciliation_rows": result.summary.get("reconciliation_rows", 0),
        },
    )
    typer.echo(f"Workflow multiagente ejecutado: {len(result.outputs)} artefactos")


@app.command("refresh-statements")
def refresh_statements() -> None:
    """Actualiza ingesta, extracción, normalización y exporte de estados financieros."""
    manifests = build_manifest_index(inbound_dir=INBOUND_DIR)
    if not manifests:
        typer.echo(f"No se encontraron documentos compatibles en: {INBOUND_DIR}")
        raise typer.Exit(code=1)

    write_manifest_index(manifests)
    extracted = extract_documents(manifests)

    manifest_index = RAW_DIR / "manifests" / "document_manifest_index.json"
    extracted_index = RAW_DIR / "extracted" / "extracted_record_index.json"
    canonical_path = CANONICAL_DIR / "canonical_financial_records.json"
    normalize_input_state = {
        "manifest_index": path_signature(manifest_index),
        "extracted_index": path_signature(extracted_index),
    }

    if stage_is_current("normalize_records", normalize_input_state, [canonical_path]):
        canonical_payload = read_json(canonical_path)
        canonical_rows = len(canonical_payload)
    else:
        canonical = normalize_records(extracted, manifests)
        canonical_rows = len(canonical)
        update_stage_state("normalize_records", normalize_input_state, [canonical_path], {"rows": canonical_rows})

    export_statements()
    run_statement_agents()
    typer.echo(
        f"Estados financieros actualizados: documentos={len(manifests)}, extraídos={len(extracted)}, canónicos={canonical_rows}"
    )


if __name__ == "__main__":
    app()
