from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pdfplumber

from src.core.config import INBOUND_DIR
from src.core.config import MANIFESTS_DIR
from src.core.models import DocumentManifest
from src.core.models import SourceFileType
from src.core.storage import read_json
from src.core.storage import write_json


SUPPORTED_EXTENSIONS = {
    ".pdf": SourceFileType.PDF,
    ".xlsx": SourceFileType.XLSX,
    ".xls": SourceFileType.XLS,
    ".csv": SourceFileType.CSV,
    ".html": SourceFileType.HTML,
    ".txt": SourceFileType.TXT,
}

FISCAL_YEAR_PATTERN = re.compile(r"(19|20)\d{2}")
CURRENCY_PATTERNS = {
    "HKD": (r"hk\$", r"\bhkd\b", r"hong kong dollars?"),
    "RMB": (r"\brmb\b", r"renminbi", r"\byuan\b"),
    "USD": (r"us\$", r"\busd\b", r"u\.s\. dollars?"),
    "EUR": (r"\beur\b", r"euro"),
}
UNIT_SCALE_PATTERNS = (
    ("hundred_millions", r"in\s+100\s+million"),
    ("millions", r"\bmillion\b"),
    ("thousands", r"\bthousand\b"),
)
PRIMARY_STATEMENT_HINTS = (
    "statement of profit or loss",
    "statement of financial position",
    "statement of cash flows",
)


def discover_source_files(inbound_dir: Path = INBOUND_DIR) -> list[Path]:
    files: list[Path] = []
    for path in inbound_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(path)
    return sorted(files)


def infer_document_manifest(file_path: Path, inbound_dir: Path = INBOUND_DIR) -> DocumentManifest:
    relative_path = file_path.relative_to(inbound_dir)
    company_folder = relative_path.parts[0] if relative_path.parts else file_path.stem
    company_id = _slugify(company_folder)
    company_name = company_folder.strip()
    fiscal_year = _infer_fiscal_year(file_path.stem)
    source_type = SUPPORTED_EXTENSIONS.get(file_path.suffix.lower(), SourceFileType.UNKNOWN)
    document_id = _build_document_id(relative_path.as_posix())
    inferred_metadata = _infer_document_metadata(file_path, source_type)
    file_signature = _file_signature(file_path)

    return DocumentManifest(
        document_id=document_id,
        company_id=company_id,
        company_name=company_name,
        fiscal_year=fiscal_year,
        source_file=relative_path.as_posix(),
        source_type=source_type,
        currency=inferred_metadata["currency"],
        unit_scale=inferred_metadata["unit_scale"],
        reporting_standard=inferred_metadata["reporting_standard"],
        metadata={
            "file_name": file_path.name,
            "file_size_bytes": file_path.stat().st_size,
            "relative_parent": relative_path.parent.as_posix(),
            "file_signature": file_signature,
        },
    )


def build_manifest_index(inbound_dir: Path = INBOUND_DIR) -> list[DocumentManifest]:
    manifests = [infer_document_manifest(path, inbound_dir=inbound_dir) for path in discover_source_files(inbound_dir)]
    return manifests


def write_manifest_index(
    manifests: list[DocumentManifest],
    output_dir: Path = MANIFESTS_DIR,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    index_path = output_dir / "document_manifest_index.json"
    payload = [manifest.model_dump(mode="json") for manifest in manifests]
    write_json(index_path, payload)

    active_documents = {manifest.document_id for manifest in manifests}
    for manifest in manifests:
        manifest_path = output_dir / f"{manifest.document_id}.json"
        write_json(manifest_path, manifest.model_dump(mode="json"))

    for manifest_path in output_dir.glob("*.json"):
        if manifest_path.name == index_path.name:
            continue
        if manifest_path.stem not in active_documents:
            manifest_path.unlink()

    return index_path


def _infer_fiscal_year(file_stem: str) -> int:
    match = FISCAL_YEAR_PATTERN.search(file_stem)
    if not match:
        raise ValueError(f"Unable to infer fiscal year from file name: {file_stem}")
    return int(match.group(0))


def _build_document_id(relative_path: str) -> str:
    digest = hashlib.sha1(relative_path.encode("utf-8")).hexdigest()[:12]
    stem = Path(relative_path).stem
    return f"{_slugify(stem)}-{digest}"


def _slugify(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", value.strip())
    return normalized.strip("_").lower()


def _file_signature(file_path: Path) -> str:
    stat = file_path.stat()
    raw = f"{file_path.as_posix()}:{stat.st_size}:{stat.st_mtime_ns}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _infer_document_metadata(file_path: Path, source_type: SourceFileType) -> dict[str, str | None]:
    if source_type != SourceFileType.PDF:
        return {
            "currency": "UNK",
            "unit_scale": "unknown",
            "reporting_standard": None,
        }

    text = _pdf_probe_text(file_path)
    normalized = _normalize_text(text)
    return {
        "currency": _infer_currency(normalized),
        "unit_scale": _infer_unit_scale(normalized),
        "reporting_standard": _infer_reporting_standard(normalized),
    }


def _pdf_probe_text(file_path: Path, max_pages: int = 12) -> str:
    sampled_pages: list[str] = []
    with pdfplumber.open(file_path) as pdf:
        for index, page in enumerate(pdf.pages[:max_pages]):
            if index >= max_pages:
                break
            text = page.extract_text() or ""
            if not text:
                continue
            sampled_pages.append(text)
    return "\n".join(sampled_pages)


def _infer_currency(text: str) -> str:
    scores: dict[str, int] = {}
    for currency, patterns in CURRENCY_PATTERNS.items():
        scores[currency] = sum(len(re.findall(pattern, text)) for pattern in patterns)
    best_currency = max(scores, key=scores.get) if scores else "UNK"
    return best_currency if scores.get(best_currency, 0) > 0 else "UNK"


def _infer_unit_scale(text: str) -> str:
    for unit_scale, pattern in UNIT_SCALE_PATTERNS:
        if re.search(pattern, text):
            return unit_scale
    return "unknown"


def _infer_reporting_standard(text: str) -> str | None:
    if "ifrs" in text:
        return "IFRS"
    if "u.s. gaap" in text or "us gaap" in text:
        return "US_GAAP"
    return None


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.lower()).strip()
