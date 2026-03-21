from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
MAPPINGS_DIR = PROJECT_ROOT / "mappings"
PROMPTS_DIR = PROJECT_ROOT / "prompts"

INBOUND_DIR = DATA_DIR / "inbound"
RAW_DIR = DATA_DIR / "raw"
STAGING_DIR = DATA_DIR / "staging"
CANONICAL_DIR = DATA_DIR / "canonical"
MARTS_DIR = DATA_DIR / "marts"
QA_DIR = DATA_DIR / "qa"
MANIFESTS_DIR = RAW_DIR / "manifests"
CACHE_DIR = RAW_DIR / "cache"
