from __future__ import annotations

from dataclasses import dataclass

from src.mcp.profiles import build_statement_mcp_profiles
from src.skills.catalog import build_statement_skill_catalog


@dataclass(frozen=True)
class AgentProfile:
    agent_id: str
    role: str
    description: str
    skills: tuple[str, ...]
    mcp_profiles: tuple[str, ...]


def build_statement_agent_profiles() -> dict[str, AgentProfile]:
    skill_ids = build_statement_skill_catalog()
    mcp_profiles = build_statement_mcp_profiles()

    profiles = (
        AgentProfile(
            agent_id="document_locator",
            role="Localizador documental",
            description="Encuentra la ubicación más fiable de los estados financieros principales dentro de cada annual report.",
            skills=("statement-location",),
            mcp_profiles=("filesystem-reports", "canonical-financials"),
        ),
        AgentProfile(
            agent_id="line_item_mapper",
            role="Mapeador contable",
            description="Asigna cada línea a una familia contable y distingue agregados, componentes y métricas directas.",
            skills=("line-item-mapping",),
            mcp_profiles=("taxonomy-store", "canonical-financials"),
        ),
        AgentProfile(
            agent_id="reconciliation_reviewer",
            role="Revisor de reconciliación",
            description="Construye métricas comparables entre años cuando la presentación cambia entre agregado y desglosado.",
            skills=("metric-reconciliation",),
            mcp_profiles=("canonical-financials",),
        ),
        AgentProfile(
            agent_id="statement_exporter",
            role="Publicador de estados",
            description="Escribe los CSVs de salida y el resumen de ejecución del workflow multiagente.",
            skills=("statement-export",),
            mcp_profiles=("canonical-financials",),
        ),
    )

    for profile in profiles:
        for skill in profile.skills:
            if skill not in skill_ids:
                raise KeyError(f"Skill desconocida en perfil de agente: {skill}")
        for mcp_profile in profile.mcp_profiles:
            if mcp_profile not in mcp_profiles:
                raise KeyError(f"MCP desconocido en perfil de agente: {mcp_profile}")

    return {profile.agent_id: profile for profile in profiles}
