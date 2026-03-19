from __future__ import annotations

from pathlib import Path

import pandas as pd
import typer

from src.analytics import compute_derived_metrics
from src.analytics import run_valuation
from src.analytics import validate_pipeline_outputs
from src.core.config import CANONICAL_DIR
from src.core.config import INBOUND_DIR
from src.core.config import RAW_DIR
from src.core.config import STAGING_DIR
from src.core.models import CanonicalFinancialRecord
from src.core.models import ExtractedRecord
from src.core.storage import read_csv_if_exists
from src.core.storage import read_json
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
    manifests = load_manifests(manifest_index)
    extracted_payload = read_json(RAW_DIR / "extracted" / "extracted_record_index.json")
    extracted_records = [ExtractedRecord.model_validate(item) for item in extracted_payload]
    canonical = normalize_records(extracted_records, manifests)
    typer.echo(f"Registros canónicos: {len(canonical)}")


@app.command("enrich-market")
def enrich_market() -> None:
    """Punto de entrada para enriquecimiento con datos externos de mercado."""
    outputs = enrich_external_data()
    typer.echo(f"Fuentes externas procesadas: {', '.join(outputs.keys())}")


@app.command("derive-metrics")
def derive_metrics() -> None:
    """Punto de entrada para cálculo de métricas derivadas."""
    payload = read_json(CANONICAL_DIR / "canonical_financial_records.json")
    records = [CanonicalFinancialRecord.model_validate(item) for item in payload]
    derived = compute_derived_metrics(records)
    typer.echo(f"Filas de métricas derivadas: {len(derived)}")


@app.command("value")
def value_company() -> None:
    """Punto de entrada para valoración DCF y por múltiplos."""
    derived = pd.read_csv(STAGING_DIR / "derived_financial_metrics.csv")
    company_profiles = read_csv_if_exists(RAW_DIR / "external" / "company_profiles.csv")
    market_prices = read_csv_if_exists(RAW_DIR / "external" / "market_prices.csv")
    macro_rates = read_csv_if_exists(RAW_DIR / "external" / "macro_rates.csv")
    fx_rates = read_csv_if_exists(RAW_DIR / "external" / "fx_rates.csv")
    peer_multiples = read_csv_if_exists(RAW_DIR / "external" / "peer_multiples.csv")
    outputs = run_valuation(derived, market_prices, macro_rates, peer_multiples, company_profiles, fx_rates)
    typer.echo(
        f"Valoraciones generadas: dcf={len(outputs['dcf'])}, multiples={len(outputs['multiples'])}, "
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
    canonical = pd.read_json(CANONICAL_DIR / "canonical_financial_records.json")
    derived = pd.read_csv(STAGING_DIR / "derived_financial_metrics.csv")
    company_profiles = read_csv_if_exists(RAW_DIR / "external" / "company_profiles.csv")
    market_prices = read_csv_if_exists(RAW_DIR / "external" / "market_prices.csv")
    market_metrics = read_csv_if_exists(STAGING_DIR / "market_metrics.csv")
    macro_rates = read_csv_if_exists(RAW_DIR / "external" / "macro_rates.csv")
    fx_rates = read_csv_if_exists(RAW_DIR / "external" / "fx_rates.csv")
    peer_multiples = read_csv_if_exists(RAW_DIR / "external" / "peer_multiples.csv")
    dcf = read_csv_if_exists(CANONICAL_DIR / "dcf_scenarios.csv")
    multiples = read_csv_if_exists(CANONICAL_DIR / "multiple_valuations.csv")
    targets = read_csv_if_exists(CANONICAL_DIR / "target_price_ranges.csv")
    outputs = export_powerbi_marts(
        canonical,
        derived,
        company_profiles,
        market_prices,
        market_metrics,
        macro_rates,
        fx_rates,
        peer_multiples,
        dcf,
        multiples,
        targets,
    )
    typer.echo(f"Marts exportados: {len(outputs)}")


if __name__ == "__main__":
    app()
