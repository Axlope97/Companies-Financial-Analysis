# External Data Conventions

Los datos externos se depositan en `data/inbound_external`.

## Estructura

```text
data/inbound_external/
  company_profiles/company_profiles.csv
  macro_rates/macro_rates.csv
  peer_multiples/peer_multiples.csv
  fx_rates/fx_rates.csv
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
