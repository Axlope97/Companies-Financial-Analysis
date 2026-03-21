# Multi-Agent Architecture for Financial Statements

## Goal

Construir una capa multiagente sobre el pipeline actual para mejorar la localización, interpretación y publicación de `income statement`, `balance sheet` y `cash flow statement`, sin delegar en agentes la parte numérica básica que debe seguir siendo determinista.

## Agents

### 1. `document_locator`
- Rol: localizar las páginas que contienen los estados principales.
- Skill: `statement-location`
- MCPs:
  - `filesystem-reports`
  - `canonical-financials`
- Salida:
  - `data/staging/statement_section_index.csv`

### 2. `line_item_mapper`
- Rol: mapear cada línea a una familia contable.
- Skill: `line-item-mapping`
- MCPs:
  - `taxonomy-store`
  - `canonical-financials`
- Salida:
  - `data/staging/statement_metric_mapping.csv`

### 3. `reconciliation_reviewer`
- Rol: resolver diferencias entre líneas agregadas y desglosadas.
- Skill: `metric-reconciliation`
- MCPs:
  - `canonical-financials`
- Salida:
  - `data/staging/statement_metric_reconciliation.csv`

### 4. `statement_exporter`
- Rol: publicar CSVs finales y resumen del workflow.
- Skill: `statement-export`
- MCPs:
  - `canonical-financials`
- Salida:
  - `data/staging/statement_agent_summary.json`

## Why this architecture solves the BEH problem

La familia `depreciation_amortization` puede aparecer de tres formas:

- agregada:
  - `Depreciation and amortization`
- desglosada:
  - `Depreciation`
  - `Amortization`
- incompleta:
  - solo una de las dos

El agente de reconciliación clasifica cada caso así:

- `aggregate_present`
- `components_complete`
- `components_partial`
- `missing`

Y genera una métrica comparable:

- si existe la línea agregada, usa la agregada;
- si no existe pero están ambos componentes, suma `depreciation + amortization`;
- si falta uno de los componentes, no inventa el dato.

## CLI

- `python -m src.cli run-statement-agents`
  - ejecuta el workflow multiagente sobre el fact table de estados financieros
- `python -m src.cli refresh-statements`
  - actualiza manifiestos, extracción, normalización, exportación de estados y workflow multiagente

## Design principle

El multiagente no sustituye al pipeline base. Lo complementa:

- parser y extracción: deterministas
- agentes: clasificación, reconciliación, trazabilidad y control de comparabilidad
