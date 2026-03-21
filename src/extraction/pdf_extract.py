from __future__ import annotations

import json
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
    "consolidated income statement",
    "consolidated statement of financial position",
    "consolidated statement of cash flows",
    "consolidated balance sheet",
)
EXTRACTOR_VERSION = "v12"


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
    numeric_count: int


def extract_documents(
    manifests: list[DocumentManifest],
    inbound_dir: Path = INBOUND_DIR,
    output_dir: Path = RAW_DIR / "extracted",
) -> list[ExtractedRecord]:
    ensure_directory(output_dir)
    all_records: list[ExtractedRecord] = []
    active_document_ids = {manifest.document_id for manifest in manifests}

    for manifest in manifests:
        document_path = inbound_dir / manifest.source_file
        record_path = output_dir / f"{manifest.document_id}.json"
        meta_path = output_dir / f"{manifest.document_id}.meta.json"
        if _can_reuse_cached_extraction(record_path, meta_path, manifest):
            payload = read_json(record_path)
            records = [ExtractedRecord.model_validate(item) for item in payload]
        else:
            records = extract_document(document_path, manifest)
            payload = [record.model_dump(mode="json") for record in records]
            write_json(record_path, payload)
            write_json(
                meta_path,
                {
                    "document_id": manifest.document_id,
                    "extractor_version": EXTRACTOR_VERSION,
                    "file_signature": manifest.metadata.get("file_signature"),
                },
            )
        all_records.extend(records)

    write_json(output_dir / "extracted_record_index.json", [r.model_dump(mode="json") for r in all_records])
    for stale_path in output_dir.glob("*.json"):
        if stale_path.name == "extracted_record_index.json":
            continue
        stem = stale_path.name.replace(".meta", "").replace(".json", "")
        if stem not in active_document_ids:
            stale_path.unlink()
    return all_records


def extract_document(document_path: Path, manifest: DocumentManifest) -> list[ExtractedRecord]:
    candidates = _scan_document(document_path, manifest)
    return _choose_best_candidates(candidates, manifest)


def load_manifests(manifest_index_path: Path) -> list[DocumentManifest]:
    payload = read_json(manifest_index_path)
    return [DocumentManifest.model_validate(item) for item in payload]


def _scan_document(document_path: Path, manifest: DocumentManifest) -> list[Candidate]:
    metrics = load_taxonomy("reported_fundamental")
    candidates: list[Candidate] = []
    active_statement_type: str | None = None
    continuation_pages_remaining = 0

    with pdfplumber.open(document_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = page.extract_text() or ""
            statement_type = _primary_statement_type(text, manifest)
            if statement_type is not None:
                active_statement_type = statement_type
                continuation_pages_remaining = 1 if manifest.company_id == "ckh" and statement_type in {
                    StatementType.BALANCE_SHEET.value,
                    StatementType.CASH_FLOW_STATEMENT.value,
                } else 0
            elif (
                manifest.company_id == "ckh"
                and continuation_pages_remaining > 0
                and active_statement_type is not None
                and _is_statement_continuation_page(text)
            ):
                statement_type = active_statement_type
                continuation_pages_remaining -= 1
            else:
                active_statement_type = None
                continuation_pages_remaining = 0
                continue
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            for line in lines:
                normalized_line = _normalize_text(line)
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
                parsed = _extract_metric_values(line, matched_alias)
                if len(parsed) < 2:
                    continue
                score = 100
                if metric.statement_type == statement_type:
                    score += 50
                if normalized_line.startswith(matched_alias):
                    score += 10
                score += _page_section_bonus(metric.metric_code, text)
                if len(parsed) > 2:
                    score -= min((len(parsed) - 2) * 15, 45)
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
                        numeric_count=len(parsed),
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
                unit_scale=manifest.unit_scale,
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
    if (
        "statement of profit or loss" in normalized
        or "comprehensive income" in normalized
        or "income statement" in normalized
    ):
        return StatementType.INCOME_STATEMENT.value
    if "statement of financial position" in normalized or "balance sheet" in normalized:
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


def _primary_statement_type(page_text: str, manifest: DocumentManifest) -> str | None:
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    if not lines:
        return None
    header_lines = [_normalize_text(line) for line in lines[:8]]
    header_text = "\n".join(header_lines)
    first_line = header_lines[0]
    if "notes to the financial statements" in header_text:
        return None
    if manifest.company_id == "ckh":
        if any(flag in header_text for flag in ("(continued)", "operating segment information", "reconciliation from")):
            return None
        if first_line == "consolidated income statement":
            return StatementType.INCOME_STATEMENT.value
        if first_line == "consolidated statement of financial position":
            return StatementType.BALANCE_SHEET.value
        if first_line == "consolidated statement of cash flows":
            return StatementType.CASH_FLOW_STATEMENT.value
        return None
    return _detect_statement_type(header_text) if any(title in header_text for title in PRIMARY_STATEMENT_TITLES) else None


def _is_statement_continuation_page(page_text: str) -> bool:
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    if not lines:
        return False
    header_text = "\n".join(_normalize_text(line) for line in lines[:6])
    if "notes to the financial statements" in header_text:
        return False
    return any(
        marker in header_text
        for marker in (
            "2024 # 2024 2023",
            "capital and reserves",
            "analysis of cash, liquid funds and other listed investments",
            "financing activities",
            "2023 # 2023 2022",
            "2022 # 2022 2021",
            "2021 # 2021 2020",
            "2020 # 2020 2019",
            "2019 # 2019 2018",
        )
    )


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
    values = _all_numbers(line)
    if len(values) >= 2:
        return values[-2:]
    return values


def _extract_metric_values(line: str, matched_alias: str) -> list[Decimal]:
    normalized_line = _normalize_text(line)
    alias_index = normalized_line.find(matched_alias)
    if alias_index == -1:
        return _extract_numbers(line)

    source_text = line[alias_index + len(matched_alias) :]
    values = _all_numbers(source_text)
    while len(values) > 2 and abs(values[0]) < 100:
        values = values[1:]
    values = _collapse_adjacent_duplicates(values)
    if len(values) >= 2:
        return values[:2]
    return values


def _all_numbers(line: str) -> list[Decimal]:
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
    return values


def _collapse_adjacent_duplicates(values: list[Decimal]) -> list[Decimal]:
    collapsed: list[Decimal] = []
    for value in values:
        if collapsed and collapsed[-1] == value:
            continue
        collapsed.append(value)
    return collapsed


def _can_reuse_cached_extraction(record_path: Path, meta_path: Path, manifest: DocumentManifest) -> bool:
    if not record_path.exists() or not meta_path.exists():
        return False
    try:
        metadata = read_json(meta_path)
    except json.JSONDecodeError:
        return False
    return (
        metadata.get("extractor_version") == EXTRACTOR_VERSION
        and metadata.get("file_signature") == manifest.metadata.get("file_signature")
    )
