from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pdfplumber

from src.core.config import INBOUND_DIR
from src.core.config import RAW_DIR
from src.core.models import DocumentManifest
from src.core.models import ExtractedRecord
from src.core.models import ExtractionMethod
from src.core.models import StatementType
from src.core.storage import ensure_directory
from src.core.storage import read_json
from src.core.storage import write_json
from src.core.taxonomy import MetricDefinition
from src.core.taxonomy import load_taxonomy


NUMBER_PATTERN = re.compile(r"\(?[A-Z$€£HKRMB']*\d[\d,]*\.?\d*\)?")
WHITESPACE_PATTERN = re.compile(r"\s+")
PRIMARY_STATEMENT_TITLES = (
    "consolidated statement of profit or loss",
    "consolidated statement of financial position",
    "consolidated statement of cash flows",
)


@dataclass
class Candidate:
    metric: MetricDefinition
    value_current: Decimal
    value_prior: Decimal | None
    page_number: int
    raw_line: str
    statement_type: str
    page_text: str
    score: int


def extract_documents(
    manifests: list[DocumentManifest],
    inbound_dir: Path = INBOUND_DIR,
    output_dir: Path = RAW_DIR / "extracted",
) -> list[ExtractedRecord]:
    ensure_directory(output_dir)
    all_records: list[ExtractedRecord] = []

    for manifest in manifests:
        document_path = inbound_dir / manifest.source_file
        records = extract_document(document_path, manifest)
        payload = [record.model_dump(mode="json") for record in records]
        write_json(output_dir / f"{manifest.document_id}.json", payload)
        all_records.extend(records)

    write_json(output_dir / "extracted_record_index.json", [r.model_dump(mode="json") for r in all_records])
    return all_records


def extract_document(document_path: Path, manifest: DocumentManifest) -> list[ExtractedRecord]:
    candidates = _scan_document(document_path)
    return _choose_best_candidates(candidates, manifest)


def load_manifests(manifest_index_path: Path) -> list[DocumentManifest]:
    payload = read_json(manifest_index_path)
    return [DocumentManifest.model_validate(item) for item in payload]


def _scan_document(document_path: Path) -> list[Candidate]:
    metrics = load_taxonomy("reported_fundamental")
    candidates: list[Candidate] = []

    with pdfplumber.open(document_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = page.extract_text() or ""
            if not _is_primary_statement_page(text):
                continue
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            statement_type = _detect_statement_type(text)
            for line in lines:
                normalized_line = _normalize_text(line)
                parsed = _extract_numbers(line)
                if len(parsed) < 2:
                    continue
                if _should_skip_line(normalized_line):
                    continue
                best_match: tuple[MetricDefinition, str] | None = None
                for metric in metrics:
                    matched_aliases = [alias for alias in metric.aliases if _label_matches(alias, normalized_line)]
                    if not matched_aliases:
                        continue
                    longest_alias = max(matched_aliases, key=len)
                    if best_match is None or len(longest_alias) > len(best_match[1]):
                        best_match = (metric, longest_alias)
                if best_match is None:
                    continue
                metric, matched_alias = best_match
                score = 100
                if metric.statement_type == statement_type:
                    score += 50
                if normalized_line.startswith(matched_alias):
                    score += 10
                score += _page_section_bonus(metric.metric_code, text)
                candidates.append(
                    Candidate(
                        metric=metric,
                        value_current=parsed[0],
                        value_prior=parsed[1] if len(parsed) > 1 else None,
                        page_number=page_number,
                        raw_line=line,
                        statement_type=statement_type,
                        page_text=text,
                        score=score,
                    )
                )
    return candidates


def _choose_best_candidates(candidates: list[Candidate], manifest: DocumentManifest) -> list[ExtractedRecord]:
    grouped: dict[tuple[str, int], list[Candidate]] = defaultdict(list)
    for candidate in candidates:
        grouped[(candidate.metric.metric_code, manifest.fiscal_year)].append(candidate)
        if candidate.value_prior is not None:
            grouped[(candidate.metric.metric_code, manifest.fiscal_year - 1)].append(candidate)

    records: list[ExtractedRecord] = []
    for (metric_code, fiscal_year), items in grouped.items():
        best = sorted(items, key=lambda item: (item.score, -item.page_number), reverse=True)[0]
        value = best.value_current if fiscal_year == manifest.fiscal_year else best.value_prior
        if value is None:
            continue
        records.append(
            ExtractedRecord(
                document_id=manifest.document_id,
                company_id=manifest.company_id,
                fiscal_year=fiscal_year,
                statement_type=StatementType(best.statement_type),
                reported_label=best.raw_line,
                value=value,
                currency=manifest.currency,
                unit_scale="thousands",
                page_number=best.page_number,
                extraction_method=ExtractionMethod.TABLE,
                confidence_score=min(best.score / 200, 0.99),
                raw_text=best.raw_line,
                context={
                    "metric_code": metric_code,
                    "metric_name": best.metric.metric_name,
                },
            )
        )
    return sorted(records, key=lambda item: (item.fiscal_year, item.context["metric_code"]))


def _detect_statement_type(page_text: str) -> str:
    normalized = _normalize_text(page_text)
    if "statement of profit or loss" in normalized or "comprehensive income" in normalized:
        return StatementType.INCOME_STATEMENT.value
    if "statement of financial position" in normalized:
        return StatementType.BALANCE_SHEET.value
    if "statement of cash flows" in normalized:
        return StatementType.CASH_FLOW_STATEMENT.value
    return StatementType.UNKNOWN.value


def _normalize_text(value: str) -> str:
    lowered = value.lower()
    lowered = re.sub(r"\b([a-z])\s+([a-z]{2,})\b", r"\1\2", lowered)
    return WHITESPACE_PATTERN.sub(" ", lowered).strip()


def _label_matches(alias: str, normalized_line: str) -> bool:
    return normalized_line.startswith(alias) or f" {alias} " in f" {normalized_line} "


def _is_primary_statement_page(page_text: str) -> bool:
    top_lines = "\n".join(page_text.splitlines()[:8])
    normalized = _normalize_text(top_lines)
    return any(title in normalized for title in PRIMARY_STATEMENT_TITLES)


def _should_skip_line(normalized_line: str) -> bool:
    return normalized_line.startswith("notes ") or normalized_line.startswith("note ")


def _page_section_bonus(metric_code: str, page_text: str) -> int:
    normalized = _normalize_text(page_text)
    if metric_code == "long_term_debt" and "non-current liabilities" in normalized:
        return 25
    if metric_code == "short_term_debt" and "current liabilities" in normalized:
        return 25
    if metric_code == "total_current_assets" and "current assets" in normalized:
        return 25
    if metric_code == "total_current_liabilities" and "current liabilities" in normalized:
        return 25
    return 0


def _extract_numbers(line: str) -> list[Decimal]:
    values: list[Decimal] = []
    for token in NUMBER_PATTERN.findall(line):
        cleaned = token.replace("RMB", "").replace("HK$", "").replace("$", "").replace(",", "").replace("'", "")
        cleaned = cleaned.strip()
        if not cleaned:
            continue
        sign = -1 if cleaned.startswith("(") and cleaned.endswith(")") else 1
        cleaned = cleaned.replace("(", "").replace(")", "")
        if cleaned.count(".") > 1:
            continue
        try:
            values.append(Decimal(cleaned) * sign)
        except Exception:
            continue
    if len(values) >= 2:
        return values[-2:]
    return values
