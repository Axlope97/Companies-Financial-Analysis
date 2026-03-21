from __future__ import annotations

from dataclasses import dataclass

from src.core.config import CANONICAL_DIR
from src.core.config import INBOUND_DIR
from src.core.config import MAPPINGS_DIR
from src.core.config import MARTS_DIR
from src.core.config import RAW_DIR
from src.core.config import STAGING_DIR


@dataclass(frozen=True)
class MCPProfile:
    profile_id: str
    purpose: str
    resources: tuple[str, ...]


def build_statement_mcp_profiles() -> dict[str, MCPProfile]:
    profiles = (
        MCPProfile(
            profile_id="filesystem-reports",
            purpose="Acceso a annual reports, manifiestos y extracciones intermedias.",
            resources=(
                INBOUND_DIR.as_posix(),
                RAW_DIR.as_posix(),
            ),
        ),
        MCPProfile(
            profile_id="taxonomy-store",
            purpose="Lectura de taxonomías y reglas de mapping canónicas.",
            resources=(MAPPINGS_DIR.as_posix(),),
        ),
        MCPProfile(
            profile_id="canonical-financials",
            purpose="Acceso a los registros canónicos y a los CSVs de estados financieros.",
            resources=(
                CANONICAL_DIR.as_posix(),
                STAGING_DIR.as_posix(),
                MARTS_DIR.as_posix(),
            ),
        ),
    )
    return {profile.profile_id: profile for profile in profiles}
