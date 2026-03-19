from __future__ import annotations

from datetime import UTC, datetime
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SourceFileType(str, Enum):
    PDF = "pdf"
    XLSX = "xlsx"
    XLS = "xls"
    CSV = "csv"
    HTML = "html"
    TXT = "txt"
    UNKNOWN = "unknown"


class StatementType(str, Enum):
    BALANCE_SHEET = "balance_sheet"
    INCOME_STATEMENT = "income_statement"
    CASH_FLOW_STATEMENT = "cash_flow_statement"
    EQUITY_STATEMENT = "equity_statement"
    KPI = "kpi"
    NOTES = "notes"
    UNKNOWN = "unknown"


class FiscalPeriod(str, Enum):
    FY = "FY"
    H1 = "H1"
    Q1 = "Q1"
    Q2 = "Q2"
    Q3 = "Q3"
    Q4 = "Q4"
    YTD = "YTD"
    UNKNOWN = "UNKNOWN"


class ExtractionMethod(str, Enum):
    TABLE = "table"
    OCR = "ocr"
    LLM = "llm"
    MANUAL = "manual"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class ReviewStatus(str, Enum):
    PENDING = "pending"
    REVIEW_REQUIRED = "review_required"
    APPROVED = "approved"
    REJECTED = "rejected"


class MetricDomain(str, Enum):
    REPORTED_FUNDAMENTAL = "reported_fundamental"
    DERIVED_FINANCIAL = "derived_financial"
    MARKET = "market"
    VALUATION = "valuation"
    ASSUMPTION = "assumption"


class ScenarioName(str, Enum):
    CONSERVATIVE = "conservative"
    BASE = "base"
    OPTIMISTIC = "optimistic"


class PipelineRecord(BaseModel):
    model_config = ConfigDict(use_enum_values=True, populate_by_name=True, extra="forbid")


class DocumentManifest(PipelineRecord):
    document_id: str = Field(..., description="Stable identifier for the source document.")
    company_id: str = Field(..., description="Internal company identifier.")
    company_name: str = Field(..., description="Display name for the company.")
    fiscal_year: int = Field(..., ge=1900, le=2100)
    fiscal_period: FiscalPeriod = Field(default=FiscalPeriod.FY)
    source_file: str = Field(..., description="Original file path or file name.")
    source_type: SourceFileType = Field(default=SourceFileType.UNKNOWN)
    source_url: str | None = Field(default=None, description="Optional source URL.")
    language: str | None = Field(default=None, min_length=2, max_length=10)
    currency: str = Field(..., min_length=3, max_length=3)
    unit_scale: str = Field(
        default="units",
        description="Reported scaling for the document, e.g. units, thousands, millions.",
    )
    reporting_standard: str | None = Field(
        default=None,
        description="Accounting standard if known, for example IFRS or US_GAAP.",
    )
    published_at: datetime | None = Field(default=None)
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class ExtractedRecord(PipelineRecord):
    document_id: str
    company_id: str
    fiscal_year: int = Field(..., ge=1900, le=2100)
    fiscal_period: FiscalPeriod = Field(default=FiscalPeriod.FY)
    statement_type: StatementType = Field(default=StatementType.UNKNOWN)
    reported_label: str = Field(..., min_length=1)
    value: Decimal = Field(..., description="Raw extracted numeric value.")
    currency: str = Field(..., min_length=3, max_length=3)
    unit_scale: str = Field(default="units")
    page_number: int | None = Field(default=None, ge=1)
    row_order: int | None = Field(default=None, ge=0)
    column_order: int | None = Field(default=None, ge=0)
    extraction_method: ExtractionMethod = Field(default=ExtractionMethod.UNKNOWN)
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0)
    raw_text: str | None = Field(default=None)
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class CanonicalFinancialRecord(PipelineRecord):
    record_id: str = Field(..., description="Stable identifier for the canonical record.")
    document_id: str
    company_id: str
    company_name: str
    fiscal_year: int = Field(..., ge=1900, le=2100)
    fiscal_period: FiscalPeriod = Field(default=FiscalPeriod.FY)
    statement_type: StatementType
    metric_code: str = Field(..., description="Canonical metric identifier.")
    metric_name: str = Field(..., description="Human-readable metric name.")
    reported_label: str = Field(..., min_length=1)
    source_value: Decimal = Field(..., description="Value as reported in source context.")
    normalized_value: Decimal = Field(..., description="Value normalized for downstream use.")
    currency: str = Field(..., min_length=3, max_length=3)
    unit_scale: str = Field(default="units")
    source_file: str
    source_page: int | None = Field(default=None, ge=1)
    extraction_method: ExtractionMethod = Field(default=ExtractionMethod.UNKNOWN)
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0)
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING)
    mapping_rule: str | None = Field(default=None)
    mapping_version: str = Field(default="v1")
    load_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    lineage: dict[str, Any] = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_metric_code(self) -> "CanonicalFinancialRecord":
        if not self.metric_code.strip():
            raise ValueError("metric_code must not be empty.")
        return self


class CompanyProfile(PipelineRecord):
    company_id: str
    company_name: str
    ticker: str = Field(..., min_length=1)
    exchange: str | None = Field(default=None)
    isin: str | None = Field(default=None)
    sector: str | None = Field(default=None)
    industry: str | None = Field(default=None)
    domicile_country: str | None = Field(default=None)
    reporting_currency: str = Field(..., min_length=3, max_length=3)
    benchmark_ticker: str | None = Field(default=None)
    fiscal_year_end_month: int | None = Field(default=None, ge=1, le=12)
    active: bool = Field(default=True)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("reporting_currency")
    @classmethod
    def normalize_reporting_currency(cls, value: str) -> str:
        return value.upper()


class MarketPriceRecord(PipelineRecord):
    company_id: str
    ticker: str
    trading_date: date
    open_price: Decimal | None = Field(default=None)
    high_price: Decimal | None = Field(default=None)
    low_price: Decimal | None = Field(default=None)
    close_price: Decimal
    adjusted_close: Decimal | None = Field(default=None)
    volume: int | None = Field(default=None, ge=0)
    shares_outstanding: Decimal | None = Field(default=None, ge=0)
    market_cap: Decimal | None = Field(default=None, ge=0)
    source: str
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class MarketDerivedMetric(PipelineRecord):
    company_id: str
    ticker: str
    trading_date: date
    metric_code: str
    metric_name: str
    metric_domain: MetricDomain = Field(default=MetricDomain.MARKET)
    value: Decimal
    unit: str | None = Field(default=None)
    lookback_sessions: int | None = Field(default=None, ge=1)
    benchmark_ticker: str | None = Field(default=None)
    source: str
    lineage: dict[str, Any] = Field(default_factory=dict)


class MacroRateRecord(PipelineRecord):
    rate_id: str
    country: str | None = Field(default=None)
    region: str | None = Field(default=None)
    as_of_date: date
    rate_type: str = Field(..., description="risk_free_rate, equity_risk_premium, inflation, etc.")
    value: Decimal
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    tenor: str | None = Field(default=None)
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def normalize_optional_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class FinancialDerivedMetric(PipelineRecord):
    company_id: str
    company_name: str
    fiscal_year: int = Field(..., ge=1900, le=2100)
    fiscal_period: FiscalPeriod = Field(default=FiscalPeriod.FY)
    metric_code: str
    metric_name: str
    metric_domain: MetricDomain = Field(default=MetricDomain.DERIVED_FINANCIAL)
    value: Decimal
    unit: str | None = Field(default=None)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    source_metrics: list[str] = Field(default_factory=list)
    calculation_version: str = Field(default="v1")
    lineage: dict[str, Any] = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def normalize_optional_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class ValuationAssumptionSet(PipelineRecord):
    assumption_set_id: str
    company_id: str
    as_of_date: date
    scenario_name: ScenarioName = Field(default=ScenarioName.BASE)
    risk_free_rate: Decimal
    equity_risk_premium: Decimal
    beta: Decimal
    country_risk_premium: Decimal = Field(default=Decimal("0"))
    cost_of_debt: Decimal
    tax_rate: Decimal
    terminal_growth_rate: Decimal
    benchmark_ticker: str | None = Field(default=None)
    notes: str | None = Field(default=None)
    source_summary: dict[str, Any] = Field(default_factory=dict)


class PeerMultipleRecord(PipelineRecord):
    peer_ticker: str
    as_of_date: date
    sector: str | None = Field(default=None)
    industry: str | None = Field(default=None)
    pe: Decimal | None = Field(default=None)
    pb: Decimal | None = Field(default=None)
    pfcf: Decimal | None = Field(default=None)
    ev_ebitda: Decimal | None = Field(default=None)
    ev_ebit: Decimal | None = Field(default=None)
    ev_revenue: Decimal | None = Field(default=None)
    ev_fcf: Decimal | None = Field(default=None)
    source: str


class DCFScenario(PipelineRecord):
    valuation_id: str
    company_id: str
    as_of_date: date
    scenario_name: ScenarioName
    assumption_set_id: str
    normalized_fcf: Decimal
    revenue_growth_rate: Decimal
    wacc: Decimal
    terminal_growth_rate: Decimal
    enterprise_value: Decimal
    equity_value: Decimal
    net_debt: Decimal
    diluted_shares: Decimal
    implied_price_per_share: Decimal
    notes: str | None = Field(default=None)


class MultipleValuationScenario(PipelineRecord):
    valuation_id: str
    company_id: str
    as_of_date: date
    scenario_name: ScenarioName
    multiple_type: str = Field(..., description="pe, ev_ebitda, ev_fcf, etc.")
    applied_multiple: Decimal
    base_metric_code: str
    base_metric_value: Decimal
    implied_enterprise_value: Decimal | None = Field(default=None)
    implied_equity_value: Decimal | None = Field(default=None)
    implied_price_per_share: Decimal | None = Field(default=None)
    source: str


class TargetPriceRange(PipelineRecord):
    company_id: str
    as_of_date: date
    conservative_price: Decimal
    base_price: Decimal
    optimistic_price: Decimal
    current_price: Decimal | None = Field(default=None)
    currency: str = Field(..., min_length=3, max_length=3)
    methodology: str = Field(default="dcf_and_multiples")
    summary: str | None = Field(default=None)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class AnalysisSummary(PipelineRecord):
    company_id: str
    as_of_date: date
    quality_score: Decimal | None = Field(default=None)
    solvency_score: Decimal | None = Field(default=None)
    valuation_signal: str | None = Field(default=None)
    key_strengths: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    assumptions_used: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None)
