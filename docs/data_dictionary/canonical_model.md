# Canonical Data Model

El pipeline trabaja con tres contratos principales:

## 1. `DocumentManifest`

Representa el documento de origen y sus metadatos básicos.

Campos clave:

- `document_id`
- `company_id`
- `company_name`
- `fiscal_year`
- `fiscal_period`
- `source_file`
- `source_type`
- `currency`
- `unit_scale`
- `reporting_standard`

## 2. `ExtractedRecord`

Representa una línea extraída del documento antes del mapeo canónico.

Campos clave:

- `document_id`
- `company_id`
- `statement_type`
- `reported_label`
- `value`
- `currency`
- `unit_scale`
- `page_number`
- `extraction_method`
- `confidence_score`

## 3. `CanonicalFinancialRecord`

Representa el dato ya normalizado y listo para validación y consumo analítico.

Campos clave:

- `record_id`
- `document_id`
- `company_id`
- `company_name`
- `fiscal_year`
- `fiscal_period`
- `statement_type`
- `metric_code`
- `metric_name`
- `reported_label`
- `source_value`
- `normalized_value`
- `currency`
- `unit_scale`
- `source_file`
- `source_page`
- `confidence_score`
- `review_status`
- `mapping_rule`
- `mapping_version`

## Principios del modelo

- Todo dato canónico debe mantener trazabilidad al documento y página de origen.
- La etiqueta reportada por la empresa nunca se pierde.
- La confianza de extracción y el estado de revisión forman parte del dato.
- La capa canónica debe ser estable aunque cambien prompts, agentes o técnicas de extracción.

## Extensión del modelo para análisis y valoración

Además de los contratos base, el proyecto necesita entidades para mercado, supuestos y salidas analíticas:

- `CompanyProfile`
- `MarketPriceRecord`
- `MarketDerivedMetric`
- `MacroRateRecord`
- `FinancialDerivedMetric`
- `ValuationAssumptionSet`
- `PeerMultipleRecord`
- `DCFScenario`
- `MultipleValuationScenario`
- `TargetPriceRange`
- `AnalysisSummary`

### `CompanyProfile`

Master data de la empresa: ticker, exchange, ISIN, sector, industria, benchmark y divisa de reporting.

### `MarketPriceRecord`

Serie diaria de mercado con precios OHLC, adjusted close, volumen, shares outstanding y market cap cuando exista.

### `MarketDerivedMetric`

Métricas calculadas sobre la serie diaria, por ejemplo:

- medias móviles de 50, 100, 200, 500 y 1000 sesiones;
- retornos acumulados;
- volatilidad;
- performance relativa frente a benchmark.

### `MacroRateRecord`

Variables externas para valoración:

- risk-free rate;
- equity risk premium;
- inflación;
- otras referencias macro.

### `FinancialDerivedMetric`

Ratios y métricas financieras calculadas a partir de fundamentales reportados.

### `ValuationAssumptionSet`

Conjunto de supuestos por fecha y escenario para WACC y DCF:

- risk-free rate;
- equity risk premium;
- beta;
- cost of debt;
- tax rate;
- terminal growth.

### `DCFScenario`

Resultado de valoración DCF por escenario.

### `MultipleValuationScenario`

Resultado de valoración por múltiplos por escenario y tipo de múltiplo aplicado.

### `TargetPriceRange`

Rango de precio objetivo final con escenarios conservador, base y optimista.

### `AnalysisSummary`

Resumen ejecutivo de calidad, solvencia, riesgos, fortalezas y señal de valoración.
