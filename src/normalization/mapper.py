from __future__ import annotations

import hashlib
from pathlib import Path

from src.core.config import RAW_DIR
from src.core.config import CANONICAL_DIR
from src.core.models import CanonicalFinancialRecord
from src.core.models import DocumentManifest
from src.core.models import ExtractedRecord
from src.core.models import ReviewStatus
from src.core.storage import read_csv_if_exists
from src.core.storage import write_json
from src.core.taxonomy import load_taxonomy


def normalize_records(
    extracted_records: list[ExtractedRecord],
    manifests: list[DocumentManifest],
    output_dir: Path = CANONICAL_DIR,
) -> list[CanonicalFinancialRecord]:
    manifest_lookup = {manifest.document_id: manifest for manifest in manifests}
    taxonomy = {item.metric_code: item for item in load_taxonomy("reported_fundamental")}
    company_profiles = read_csv_if_exists(RAW_DIR / "external" / "company_profiles.csv")
    currency_lookup = (
        company_profiles.set_index("company_id")["reporting_currency"].replace("", None).dropna().to_dict()
        if not company_profiles.empty and "reporting_currency" in company_profiles.columns
        else {}
    )
    staged_records: list[CanonicalFinancialRecord] = []

    for record in extracted_records:
        metric_code = record.context.get("metric_code")
        if not metric_code or metric_code not in taxonomy:
            continue
        definition = taxonomy[metric_code]
        manifest = manifest_lookup[record.document_id]
        staged_records.append(
            CanonicalFinancialRecord(
                record_id=_record_id(record.document_id, metric_code, record.fiscal_year),
                document_id=record.document_id,
                company_id=record.company_id,
                company_name=manifest.company_name,
                fiscal_year=record.fiscal_year,
                fiscal_period=record.fiscal_period,
                statement_type=record.statement_type,
                metric_code=metric_code,
                metric_name=definition.metric_name,
                reported_label=record.reported_label,
                source_value=record.value,
                normalized_value=record.value,
                currency=currency_lookup.get(record.company_id, record.currency),
                unit_scale=record.unit_scale,
                source_file=manifest.source_file,
                source_page=record.page_number,
                extraction_method=record.extraction_method,
                confidence_score=record.confidence_score,
                review_status=ReviewStatus.PENDING if record.confidence_score < 0.75 else ReviewStatus.APPROVED,
                mapping_rule="alias_page_match_v1",
                lineage=record.context,
            )
        )

    canonical_records = _deduplicate_records(staged_records, manifests)
    write_json(
        output_dir / "canonical_financial_records.json",
        [record.model_dump(mode="json") for record in canonical_records],
    )
    return canonical_records


def _record_id(document_id: str, metric_code: str, fiscal_year: int) -> str:
    digest = hashlib.sha1(f"{document_id}:{metric_code}:{fiscal_year}".encode("utf-8")).hexdigest()[:12]
    return f"{metric_code}-{fiscal_year}-{digest}"


def _deduplicate_records(
    records: list[CanonicalFinancialRecord],
    manifests: list[DocumentManifest],
) -> list[CanonicalFinancialRecord]:
    manifest_lookup = {manifest.document_id: manifest for manifest in manifests}
    best_records: dict[tuple[str, int, str], CanonicalFinancialRecord] = {}
    for record in records:
        key = (record.company_id, record.fiscal_year, record.metric_code)
        manifest_year = manifest_lookup[record.document_id].fiscal_year
        existing = best_records.get(key)
        if existing is None:
            best_records[key] = record
            continue
        existing_manifest_year = manifest_lookup[existing.document_id].fiscal_year
        current_score = _record_preference_score(record, manifest_year)
        existing_score = _record_preference_score(existing, existing_manifest_year)
        if current_score > existing_score:
            best_records[key] = record
    return sorted(best_records.values(), key=lambda item: (item.fiscal_year, item.metric_code))


def _record_preference_score(record: CanonicalFinancialRecord, manifest_year: int) -> tuple[int, float, int]:
    direct_year_match = 1 if manifest_year == record.fiscal_year else 0
    recency_bias = -abs(manifest_year - record.fiscal_year)
    return (direct_year_match, record.confidence_score, recency_bias)
