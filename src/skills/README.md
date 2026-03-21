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

8. `statement-location`
   Localiza las páginas del annual report donde viven los estados financieros principales.

9. `line-item-mapping`
   Clasifica cada línea en una familia contable y separa métricas directas, agregadas y componentes.

10. `metric-reconciliation`
   Resuelve casos como `depreciation + amortization` frente a `depreciation_and_amortization`.

11. `statement-export`
   Publica los CSVs de estados financieros y el resumen de ejecución del workflow multiagente.
