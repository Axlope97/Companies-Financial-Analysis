# Agent Skills and Flows

Skills propuestas para este proyecto:

- `annual-report-ingestion`
- `financial-table-extraction`
- `metric-mapping`
- `market-data-ingestion`
- `macro-rates-ingestion`
- `valuation-scenarios`
- `data-quality-review`
- `powerbi-export`

## Flujos sugeridos

1. `annual-report-ingestion`
   Registra documentos, genera manifiestos y valida la estructura de entrada.

2. `financial-table-extraction`
   Localiza páginas financieras, extrae líneas candidatas y produce registros extraídos.

3. `metric-mapping`
   Normaliza registros al modelo canónico con taxonomías versionadas.

4. `market-data-ingestion`
   Carga precios históricos y calcula métricas de mercado.

5. `valuation-scenarios`
   Construye supuestos, calcula WACC y genera escenarios DCF y por múltiplos.

6. `data-quality-review`
   Revisa completitud, trazabilidad y coherencia de ratios y precios objetivo.

7. `powerbi-export`
   Exporta marts fact/dim para consumo en Power BI.
