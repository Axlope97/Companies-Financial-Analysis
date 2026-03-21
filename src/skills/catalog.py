from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SkillDefinition:
    skill_id: str
    purpose: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]


def build_statement_skill_catalog() -> dict[str, SkillDefinition]:
    skills = (
        SkillDefinition(
            skill_id="statement-location",
            purpose="Identificar las páginas que contienen el income statement, balance sheet y cash flow principal.",
            inputs=("document manifest", "canonical statement facts"),
            outputs=("statement section index",),
        ),
        SkillDefinition(
            skill_id="line-item-mapping",
            purpose="Clasificar cada línea financiera dentro de una familia canónica y detectar si es agregada o componente.",
            inputs=("statement facts", "reported taxonomy"),
            outputs=("statement metric mapping",),
        ),
        SkillDefinition(
            skill_id="metric-reconciliation",
            purpose="Reconstruir métricas comparables cuando el reporte mezcla partidas agregadas y desglosadas.",
            inputs=("statement metric mapping",),
            outputs=("statement reconciliation",),
        ),
        SkillDefinition(
            skill_id="statement-export",
            purpose="Publicar los CSVs finales para Power BI y dejar trazabilidad del flujo multiagente.",
            inputs=("statement facts", "agent outputs"),
            outputs=("financial statement marts", "agent run summary"),
        ),
    )
    return {skill.skill_id: skill for skill in skills}
