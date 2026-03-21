# External Data Conventions

Los datos externos se depositan en `data/inbound_external`.

## Estructura

```text
data/inbound_external/
  company_profiles/company_profiles.csv
  macro_rates/macro_rates.csv
  peer_multiples/peer_multiples.csv
  fx_rates/fx_rates.csv
  observed_valuation_metrics/observed_valuation_metrics.csv
  market_prices/
    0392.HK.csv
```

## Regla importante de divisas

El proyecto distingue entre:

- `reporting_currency`: divisa de los estados financieros
- `quote_currency`: divisa en la que cotiza la acción

Si ambas no coinciden, la valoración convierte el precio objetivo desde la divisa de reporte a la de cotización usando `fx_rates.csv`.

Ejemplo típico:

- reportes en `RMB`
- cotización en `HKD`

En ese caso, los precios objetivo finales se exportan tanto en divisa de reporte como en divisa de cotización.

## Fallback para múltiplos observados

Si `market_prices` no tiene histórico cargado, el proyecto puede usar
`observed_valuation_metrics/observed_valuation_metrics.csv` como fuente
fallback para rellenar:

- `current_price_quote`
- `pe_observed`
- `pb_observed`
- `pfcf_observed`
- `ev_ebitda_observed`
- `ev_ebit_observed`
- `ev_revenue_observed`
- `ev_fcf_observed`

Columnas esperadas:

- `company_id`
- `ticker`
- `as_of_date`
- `current_price_quote`
- `market_cap_quote`
- `enterprise_value_quote`
- `pe_observed`
- `pb_observed`
- `pfcf_observed`
- `ev_ebitda_observed`
- `ev_ebit_observed`
- `ev_revenue_observed`
- `ev_fcf_observed`
- `source`
