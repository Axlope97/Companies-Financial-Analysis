from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from src.core.config import MAPPINGS_DIR


@dataclass(frozen=True)
class MetricDefinition:
    metric_code: str
    metric_name: str
    domain: str
    statement_type: str | None = None
    aliases: tuple[str, ...] = ()
    unit: str | None = None
    lookback_sessions: int | None = None


TAXONOMY_FILES = {
    "reported_fundamental": MAPPINGS_DIR / "reported_fundamentals_taxonomy.yaml",
    "derived_financial": MAPPINGS_DIR / "derived_financial_metrics_taxonomy.yaml",
    "market": MAPPINGS_DIR / "market_metrics_taxonomy.yaml",
    "valuation": MAPPINGS_DIR / "valuation_metrics_taxonomy.yaml",
}


@lru_cache(maxsize=8)
def load_taxonomy(domain: str) -> list[MetricDefinition]:
    path = TAXONOMY_FILES[domain]
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [
        MetricDefinition(
            metric_code=item["metric_code"],
            metric_name=item["metric_name"],
            domain=payload["domain"],
            statement_type=item.get("statement_type"),
            aliases=tuple(alias.lower() for alias in item.get("aliases", [])),
            unit=item.get("unit"),
            lookback_sessions=item.get("lookback_sessions"),
        )
        for item in payload["metrics"]
    ]


def list_taxonomy_files() -> list[Path]:
    return list(TAXONOMY_FILES.values())
