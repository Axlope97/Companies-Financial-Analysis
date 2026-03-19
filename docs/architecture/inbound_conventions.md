# Inbound Document Conventions

Los documentos de entrada deben depositarse en `data/inbound`.

## Estructura recomendada

```text
data/inbound/
  TICKER/
    TICKER_YYYY.pdf
```

Ejemplo:

```text
data/inbound/
  BEH/
    BEH_2019.pdf
    BEH_2020.pdf
```

## Reglas actuales de inferencia

La ingestión inicial infiere automáticamente:

- `company_name` a partir de la carpeta principal;
- `company_id` a partir de la carpeta principal en formato slug;
- `fiscal_year` a partir de un año de cuatro dígitos en el nombre del fichero;
- `source_type` a partir de la extensión.

## Limitaciones de esta primera versión

- `currency` se inicializa como `UNK`;
- `unit_scale` se inicializa como `unknown`;
- no se resuelven aún alias de empresa ni metadatos externos;
- si el fichero no contiene un año reconocible, la ingestión fallará para ese documento.

## Salidas generadas

La ingestión escribe:

- un manifiesto JSON por documento en `data/raw/manifests`;
- un índice global en `data/raw/manifests/document_manifest_index.json`.
