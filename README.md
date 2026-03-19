# Companies-Financial-Analysis

Proyecto para ingerir reportes anuales de empresas, extraer datos financieros, normalizarlos a un modelo canónico, enriquecerlos con datos externos y exportarlos para análisis y Power BI.

## Objetivo

El flujo del proyecto está orientado a:

- ingerir documentos financieros y sus metadatos;
- extraer tablas y métricas relevantes;
- normalizar los datos a un esquema común;
- validar trazabilidad y calidad;
- enriquecer con datos de mercado, FX y supuestos de valoración;
- exportar datasets analíticos para Power BI.

## Estructura

```text
data/         Datos de entrada, intermedios y salidas analíticas
docs/         Arquitectura, diccionario de datos y reglas
mappings/     Taxonomías y equivalencias de métricas
src/          Código fuente del proyecto
tests/        Pruebas unitarias e integración
```

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
```

## CLI

```bash
annual-reports ingest
annual-reports extract
annual-reports normalize
annual-reports enrich-market
annual-reports derive-metrics
annual-reports value
annual-reports validate
annual-reports export
```
