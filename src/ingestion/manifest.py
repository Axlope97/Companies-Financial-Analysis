from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from src.core.config import INBOUND_DIR
from src.core.config import MANIFESTS_DIR
from src.core.models import DocumentManifest
from src.core.models import SourceFileType


SUPPORTED_EXTENSIONS = {
    ".pdf": SourceFileType.PDF,
    ".xlsx": SourceFileType.XLSX,
    ".xls": SourceFileType.XLS,
    ".csv": SourceFileType.CSV,
    ".html": SourceFileType.HTML,
    ".txt": SourceFileType.TXT,
}

FISCAL_YEAR_PATTERN = re.compile(r"(19|20)\d{2}")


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

    return DocumentManifest(
        document_id=document_id,
        company_id=company_id,
        company_name=company_name,
        fiscal_year=fiscal_year,
        source_file=relative_path.as_posix(),
        source_type=source_type,
        currency="UNK",
        unit_scale="unknown",
        metadata={
            "file_name": file_path.name,
            "file_size_bytes": file_path.stat().st_size,
            "relative_parent": relative_path.parent.as_posix(),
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
    index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    for manifest in manifests:
        manifest_path = output_dir / f"{manifest.document_id}.json"
        manifest_path.write_text(
            json.dumps(manifest.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )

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
