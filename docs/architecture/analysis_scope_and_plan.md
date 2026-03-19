# Analysis Scope and Development Plan

## Final analytical objective

The project is intended to support a standardized company analysis workflow that covers:

1. Historical financial statement extraction
2. Multi-year time series construction
3. Profitability, solvency and quality metrics
4. Free cash flow calculation
5. WACC estimation
6. DCF valuation
7. Historical and market multiple valuation
8. Target price range generation

The data platform therefore needs to combine:

- reported fundamentals from annual reports;
- derived financial metrics;
- external market data;
- external macro and valuation inputs;
- assumptions and scenario parameters used in the final analysis.

## Data domains

The model should be organized into five domains.

### 1. Reported fundamentals

Data extracted from annual reports and 10-K statements.

Core metrics:

- Revenue
- Cost of Revenue
- Gross Profit
- Operating Income
- EBIT
- EBITDA
- Interest Expense
- Income Before Tax
- Tax Provision
- Net Income
- Diluted EPS
- Weighted Average Shares Diluted
- Cash and Cash Equivalents
- Short Term Investments
- Accounts Receivable
- Inventory
- Other Current Assets
- Total Current Assets
- PP&E
- Goodwill
- Intangible Assets
- Other Noncurrent Assets
- Total Assets
- Short Term Debt
- Current Portion of Long Term Debt
- Accounts Payable
- Other Current Liabilities
- Total Current Liabilities
- Long Term Debt
- Deferred Tax Liabilities
- Other Noncurrent Liabilities
- Total Liabilities
- Shareholders Equity
- Operating Cash Flow
- Capital Expenditures
- Depreciation and Amortization
- Acquisitions
- Dividends Paid
- Share Repurchases

### 2. Derived financial metrics

Metrics calculated from reported fundamentals.

Core metrics:

- Revenue Growth
- Revenue CAGR
- EPS Growth
- EPS CAGR
- Gross Margin
- EBITDA Margin
- Operating Margin
- Net Margin
- Operating Cash Flow Margin
- FCF Margin
- Cost of Revenue Ratio
- SG&A Margin
- R&D Margin
- ROA
- ROE
- ROIC
- ROCE
- Current Ratio
- Cash Ratio
- Debt to Equity
- Total Debt
- Net Debt
- Net Debt / EBITDA
- Intangibles Ratio
- Net Working Capital
- Change in Net Working Capital
- NOPAT
- Free Cash Flow
- FCF / Net Income
- FCF CAGR
- Dividend per Share
- Payout Ratio
- Dividend Growth
- Dividend CAGR
- Cash Conversion
- Capex Intensity
- Reinvestment Rate
- Incremental Operating Margin

### 3. External market data

Required because annual reports do not provide sufficient market context.

Core datasets:

- Daily adjusted close
- Daily open, high, low, close, volume
- Market capitalization history when available
- Shares outstanding history when available
- Rolling moving averages: 50, 100, 200, 500 and 1000 sessions
- 52-week high and low
- Price return series: 1M, 3M, 6M, 1Y, 3Y, 5Y
- Historical volatility
- Relative performance vs benchmark

### 4. External valuation inputs

Needed for WACC and fair value calculations.

Core inputs:

- Risk-free rate
- Equity risk premium
- Beta
- Country risk premium if applicable
- Cost of debt fallback
- Effective tax rate fallback
- Terminal growth assumption
- Benchmark index
- Sector and industry classification
- Historical peer multiples when used

### 5. Analysis outputs

Final outputs for Power BI and downstream analysis.

Core outputs:

- Historical financial panel by company and fiscal year
- Market data panel by company and trading date
- Valuation assumptions by analysis date
- DCF scenarios: conservative, base, optimistic
- Multiples valuation scenarios
- Implied enterprise value
- Implied equity value
- Implied price per share
- Price target range
- Quality and solvency summary

## External sources required

The pipeline should include external connectors beyond annual reports.

### Market data sources

Needed for:

- share price;
- moving averages including 1000 sessions;
- return series;
- volatility;
- benchmark comparison;
- market cap support.

Recommended fields:

- ticker
- exchange
- trading_date
- open
- high
- low
- close
- adjusted_close
- volume

### Macro and discount rate sources

Needed for:

- risk-free rate;
- equity risk premium;
- terminal growth sanity checks;
- potentially inflation or long-term growth references.

Recommended fields:

- country
- date
- risk_free_rate
- equity_risk_premium
- inflation_reference

### Company profile and classification sources

Needed for:

- ticker normalization;
- sector and industry;
- country exposure;
- reporting currency;
- listing metadata.

Recommended fields:

- company_id
- ticker
- isin
- exchange
- sector
- industry
- domicile_country
- reporting_currency

### Peer and multiples sources

Needed when valuation by market multiples is based on peers rather than static heuristic bands.

Recommended fields:

- peer_ticker
- sector
- date
- pe
- pb
- pfcf
- ev_ebitda
- ev_ebit
- ev_revenue
- ev_fcf

## Canonical data model extension

The original three contracts are not enough for the final analytical objective. The model should evolve to include the following entities.

### Core ingestion entities

- `DocumentManifest`
- `ExtractedRecord`
- `CanonicalFinancialRecord`

### New master and market entities

- `CompanyProfile`
- `MarketPriceRecord`
- `MarketDerivedMetric`
- `MacroRateRecord`
- `ValuationAssumptionSet`
- `PeerMultipleRecord`

### New analytical entities

- `FinancialDerivedMetric`
- `DCFScenario`
- `MultipleValuationScenario`
- `TargetPriceRange`
- `AnalysisSummary`

## Reformulated development plan

### Phase 1. Foundations

1. Consolidate repository structure and project configuration.
2. Expand the canonical model to include market data, macro inputs, assumptions and valuation outputs.
3. Define metric taxonomy for:
   - reported fundamentals;
   - derived financial metrics;
   - market metrics;
   - valuation metrics.

### Phase 2. Ingestion pipelines

4. Implement annual report ingestion with source manifests.
5. Implement market data ingestion for daily price history and long moving averages.
6. Implement external macro and discount rate ingestion.
7. Implement company profile ingestion and ticker normalization.

### Phase 3. Extraction and normalization

8. Build extraction pipeline for financial statements from reports.
9. Normalize extracted labels to canonical financial metrics.
10. Version mapping rules and preserve traceability to page and source label.

### Phase 4. Derived analytics

11. Build historical series assembly for 5 to 10 fiscal years.
12. Calculate derived accounting and cash flow metrics.
13. Calculate market-derived metrics from trading history.
14. Calculate WACC inputs and fallback logic.

### Phase 5. Valuation layer

15. Implement DCF engine with conservative, base and optimistic scenarios.
16. Implement valuation by multiples using:
   - heuristic ranges;
   - historical multiples;
   - peer multiples when available.
17. Generate target price ranges and valuation summaries.

### Phase 6. Quality and delivery

18. Add validation rules for accounting consistency, market data completeness and valuation assumptions.
19. Export curated tables to Power BI oriented marts.
20. Add skills and agent flows for ingestion, mapping, validation and valuation analysis.

## Power BI target marts

The export layer should produce at least these marts:

- `dim_company`
- `dim_period`
- `dim_trading_date`
- `dim_metric`
- `dim_assumption_set`
- `fact_reported_financials`
- `fact_derived_financials`
- `fact_market_prices`
- `fact_market_metrics`
- `fact_macro_rates`
- `fact_peer_multiples`
- `fact_dcf_scenarios`
- `fact_multiple_valuations`
- `fact_target_prices`

## Agent and skill implications

The agent layer should be expanded to cover both fundamentals and external data.

Recommended agent roles:

- report ingestion agent
- financial extraction agent
- metric mapping agent
- market data ingestion agent
- macro inputs agent
- valuation engine agent
- data quality agent
- power bi export agent

Recommended skills:

- `annual-report-ingestion`
- `financial-table-extraction`
- `metric-mapping`
- `market-data-ingestion`
- `macro-rates-ingestion`
- `valuation-scenarios`
- `data-quality-review`
- `powerbi-export`
