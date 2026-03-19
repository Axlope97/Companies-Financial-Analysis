from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.analytics.market_metrics import compute_market_metrics
from src.core.config import CANONICAL_DIR
from src.core.storage import write_dataframe_csv
from src.core.storage import write_json


DEFAULT_ASSUMPTIONS = {
    "risk_free_rate": 0.035,
    "equity_risk_premium": 0.055,
    "beta": 1.0,
    "cost_of_debt_fallback": 0.05,
    "tax_rate_fallback": 0.21,
    "terminal_growth_rate": 0.025,
}


def run_valuation(
    derived_financials: pd.DataFrame,
    market_prices: pd.DataFrame,
    macro_rates: pd.DataFrame,
    peer_multiples: pd.DataFrame,
    company_profiles: pd.DataFrame,
    fx_rates: pd.DataFrame,
    output_dir: Path = CANONICAL_DIR,
) -> dict[str, pd.DataFrame]:
    market_metrics = compute_market_metrics(market_prices)
    latest_financials = _select_valuation_base(derived_financials)

    if latest_financials.empty:
        empty = pd.DataFrame()
        write_dataframe_csv(empty, output_dir / "dcf_scenarios.csv")
        write_dataframe_csv(empty, output_dir / "multiple_valuations.csv")
        write_dataframe_csv(empty, output_dir / "target_price_ranges.csv")
        return {"dcf": empty, "multiples": empty, "targets": empty}

    financials_enriched = _attach_company_profiles(latest_financials, company_profiles)
    assumptions = _build_assumptions(financials_enriched, macro_rates)
    dcf = _dcf_scenarios(financials_enriched, assumptions)
    multiples = _multiple_scenarios(financials_enriched, peer_multiples)
    targets = _target_ranges(dcf, multiples, financials_enriched, fx_rates, market_metrics)

    write_dataframe_csv(dcf, output_dir / "dcf_scenarios.csv")
    write_dataframe_csv(multiples, output_dir / "multiple_valuations.csv")
    write_dataframe_csv(targets, output_dir / "target_price_ranges.csv")
    write_json(output_dir / "valuation_assumptions.json", assumptions.to_dict(orient="records"))
    return {"dcf": dcf, "multiples": multiples, "targets": targets, "market_metrics": market_metrics}


def _select_valuation_base(derived_financials: pd.DataFrame) -> pd.DataFrame:
    if derived_financials.empty:
        return pd.DataFrame()
    selected_rows: list[pd.Series] = []
    for _, group in derived_financials.sort_values("fiscal_year").groupby("company_id"):
        valuation_ready = group[
            group["revenue"].notna()
            & group.get("net_income", pd.Series(index=group.index)).notna()
            & group.get("diluted_eps", pd.Series(index=group.index)).notna()
            & group.get("operating_cash_flow", pd.Series(index=group.index)).notna()
        ]
        chosen = valuation_ready.tail(1) if not valuation_ready.empty else group.tail(1)
        selected_rows.append(chosen.iloc[0])
    return pd.DataFrame(selected_rows).reset_index(drop=True)


def _attach_company_profiles(financials: pd.DataFrame, company_profiles: pd.DataFrame) -> pd.DataFrame:
    if company_profiles.empty:
        return financials.assign(
            ticker=None,
            sector=None,
            industry=None,
            reporting_currency="RMB",
            quote_currency="RMB",
        )
    profile_cols = [
        "company_id",
        "ticker",
        "sector",
        "industry",
        "reporting_currency",
        "quote_currency",
    ]
    existing = [col for col in profile_cols if col in company_profiles.columns]
    merged = financials.merge(company_profiles[existing], on="company_id", how="left")
    if "reporting_currency" not in merged.columns:
        merged["reporting_currency"] = "RMB"
    if "quote_currency" not in merged.columns:
        merged["quote_currency"] = merged["reporting_currency"]
    merged["quote_currency"] = merged["quote_currency"].fillna(merged["reporting_currency"])
    return merged


def _build_assumptions(financials: pd.DataFrame, macro_rates: pd.DataFrame) -> pd.DataFrame:
    df = financials.copy()
    df["risk_free_rate"] = _macro_value(macro_rates, "risk_free_rate", DEFAULT_ASSUMPTIONS["risk_free_rate"])
    df["equity_risk_premium"] = _macro_value(
        macro_rates, "equity_risk_premium", DEFAULT_ASSUMPTIONS["equity_risk_premium"]
    )
    df["beta"] = DEFAULT_ASSUMPTIONS["beta"]
    if "tax_rate" in df.columns:
        df["tax_rate"] = df["tax_rate"].fillna(DEFAULT_ASSUMPTIONS["tax_rate_fallback"])
    else:
        df["tax_rate"] = DEFAULT_ASSUMPTIONS["tax_rate_fallback"]
    if "interest_expense" in df.columns and "total_debt" in df.columns:
        df["cost_of_debt"] = (df["interest_expense"].abs() / df["total_debt"].replace({0: pd.NA})).fillna(
            DEFAULT_ASSUMPTIONS["cost_of_debt_fallback"]
        )
    else:
        df["cost_of_debt"] = DEFAULT_ASSUMPTIONS["cost_of_debt_fallback"]
    df["terminal_growth_rate"] = DEFAULT_ASSUMPTIONS["terminal_growth_rate"]
    return df


def _dcf_scenarios(financials: pd.DataFrame, assumptions: pd.DataFrame) -> pd.DataFrame:
    df = financials.merge(
        assumptions[
            ["company_id", "risk_free_rate", "equity_risk_premium", "beta", "cost_of_debt", "tax_rate", "terminal_growth_rate"]
        ],
        on="company_id",
        how="left",
        suffixes=("", "_assumption"),
    )
    results: list[dict[str, float | str]] = []
    scenario_growth = {"conservative": 0.6, "base": 1.0, "optimistic": 1.2}

    for _, row in df.iterrows():
        revenue_growth = float(row.get("revenue_growth", 0.03) if pd.notna(row.get("revenue_growth", 0.03)) else 0.03)
        fcf = float(row.get("free_cash_flow_simple", row.get("operating_cash_flow", 0)))
        total_debt = float(row.get("total_debt", 0) or 0)
        shareholders_equity = float(row.get("shareholders_equity", 0) or 0)
        cash = float(row.get("cash_and_equivalents", 0) or 0)
        diluted_eps = float(row.get("diluted_eps", 0) or 0)
        net_income = float(row.get("net_income", 0) or 0)
        diluted_shares = net_income / diluted_eps if diluted_eps not in (0, None) else 1
        tax_rate = row.get("tax_rate_assumption", row.get("tax_rate", DEFAULT_ASSUMPTIONS["tax_rate_fallback"]))
        cost_of_debt = row.get("cost_of_debt_assumption", row.get("cost_of_debt", DEFAULT_ASSUMPTIONS["cost_of_debt_fallback"]))
        terminal_growth_rate = row.get("terminal_growth_rate_assumption", row.get("terminal_growth_rate", DEFAULT_ASSUMPTIONS["terminal_growth_rate"]))
        cost_of_equity = row["risk_free_rate"] + row["beta"] * row["equity_risk_premium"]
        market_equity_proxy = shareholders_equity if shareholders_equity > 0 else max(net_income * 15, 1)
        total_capital = max(market_equity_proxy + total_debt, 1)
        wacc = (
            (market_equity_proxy / total_capital) * cost_of_equity
            + (total_debt / total_capital) * (cost_of_debt * (1 - tax_rate))
        )
        for scenario, multiplier in scenario_growth.items():
            growth = revenue_growth * multiplier
            projected_fcf = [fcf * ((1 + growth) ** year) for year in range(1, 6)]
            discounted = [value / ((1 + wacc) ** year) for year, value in enumerate(projected_fcf, start=1)]
            terminal_value = projected_fcf[-1] * (1 + terminal_growth_rate) / max(
                wacc - terminal_growth_rate, 0.01
            )
            enterprise_value = sum(discounted) + terminal_value / ((1 + wacc) ** 5)
            net_debt = total_debt - cash
            equity_value = enterprise_value - net_debt
            implied_price = equity_value / max(diluted_shares, 1)
            results.append(
                {
                    "company_id": row["company_id"],
                    "scenario_name": scenario,
                    "normalized_fcf": fcf,
                    "revenue_growth_rate": growth,
                    "wacc": wacc,
                    "terminal_growth_rate": terminal_growth_rate,
                    "enterprise_value": enterprise_value,
                    "equity_value": equity_value,
                    "net_debt": net_debt,
                    "diluted_shares": diluted_shares,
                    "implied_price_per_share": implied_price,
                }
            )
    return pd.DataFrame(results)


def _multiple_scenarios(financials: pd.DataFrame, peer_multiples: pd.DataFrame) -> pd.DataFrame:
    heuristics = {
        "pe": {"conservative": 15, "base": 17.5, "optimistic": 20},
        "ev_ebitda": {"conservative": 8, "base": 10, "optimistic": 12},
        "pfcf": {"conservative": 15, "base": 20, "optimistic": 25},
    }
    sector_lookup = peer_multiples.groupby("sector").mean(numeric_only=True).to_dict(orient="index") if not peer_multiples.empty and "sector" in peer_multiples.columns else {}
    results: list[dict[str, float | str]] = []

    for _, row in financials.iterrows():
        sector_multiples = sector_lookup.get(row.get("sector"), {})
        diluted_eps = float(row.get("diluted_eps", 0) or 0)
        net_income = float(row.get("net_income", 0) or 0)
        diluted_shares = net_income / diluted_eps if diluted_eps not in (0, None) else 1
        ebitda = float(row.get("ebitda", row.get("operating_income", 0) + row.get("depreciation_amortization", 0)) or 0)
        fcf = float(row.get("free_cash_flow_simple", 0) or 0)
        for multiple_type, scenarios in heuristics.items():
            for scenario, fallback_multiple in scenarios.items():
                applied_multiple = float(sector_multiples.get(multiple_type, fallback_multiple))
                if multiple_type == "pe":
                    equity_value = net_income * applied_multiple
                    implied_price = equity_value / max(diluted_shares, 1)
                    base_value = diluted_eps
                elif multiple_type == "ev_ebitda":
                    equity_value = ebitda * applied_multiple
                    implied_price = equity_value / max(diluted_shares, 1)
                    base_value = ebitda
                else:
                    equity_value = fcf * applied_multiple
                    implied_price = equity_value / max(diluted_shares, 1)
                    base_value = fcf
                results.append(
                    {
                        "company_id": row["company_id"],
                        "scenario_name": scenario,
                        "multiple_type": multiple_type,
                        "applied_multiple": applied_multiple,
                        "base_metric_value": base_value,
                        "implied_equity_value": equity_value,
                        "implied_price_per_share": implied_price,
                    }
                )
    return pd.DataFrame(results)


def _target_ranges(
    dcf: pd.DataFrame,
    multiples: pd.DataFrame,
    financials: pd.DataFrame,
    fx_rates: pd.DataFrame,
    market_metrics: pd.DataFrame,
) -> pd.DataFrame:
    financial_lookup = financials.set_index("company_id").to_dict(orient="index") if not financials.empty else {}
    latest_market = (
        market_metrics.sort_values("trading_date").groupby("ticker", as_index=False).tail(1)
        if not market_metrics.empty and "ticker" in market_metrics.columns
        else pd.DataFrame()
    )
    current_price_lookup = {}
    if not latest_market.empty:
        price_column = "adjusted_close" if "adjusted_close" in latest_market.columns else "close"
        current_price_lookup = latest_market.set_index("ticker")[price_column].to_dict()
    results = []
    for company_id, dcf_group in dcf.groupby("company_id"):
        multiple_group = multiples[multiples["company_id"] == company_id]
        company_info = financial_lookup.get(company_id, {})
        reporting_currency = company_info.get("reporting_currency", "RMB")
        quote_currency = company_info.get("quote_currency", reporting_currency)
        fx_rate = _fx_rate(fx_rates, reporting_currency, quote_currency)
        ticker = company_info.get("ticker")
        conservative_reporting = _scenario_price(dcf_group, multiple_group, "conservative")
        base_reporting = _scenario_price(dcf_group, multiple_group, "base")
        optimistic_reporting = _scenario_price(dcf_group, multiple_group, "optimistic")
        results.append(
            {
                "company_id": company_id,
                "reporting_currency": reporting_currency,
                "quote_currency": quote_currency,
                "fx_rate_reporting_to_quote": fx_rate,
                "conservative_price_reporting": conservative_reporting,
                "base_price_reporting": base_reporting,
                "optimistic_price_reporting": optimistic_reporting,
                "conservative_price_quote": conservative_reporting * fx_rate,
                "base_price_quote": base_reporting * fx_rate,
                "optimistic_price_quote": optimistic_reporting * fx_rate,
                "current_price_quote": current_price_lookup.get(ticker),
            }
        )
    return pd.DataFrame(results)


def _scenario_price(dcf_group: pd.DataFrame, multiple_group: pd.DataFrame, scenario_name: str) -> float:
    dcf_price = dcf_group.loc[dcf_group["scenario_name"] == scenario_name, "implied_price_per_share"].mean()
    multiple_price = multiple_group.loc[
        multiple_group["scenario_name"] == scenario_name, "implied_price_per_share"
    ].mean()
    prices = [value for value in [dcf_price, multiple_price] if pd.notna(value)]
    return float(sum(prices) / len(prices)) if prices else 0.0


def _macro_value(macro_rates: pd.DataFrame, rate_type: str, fallback: float) -> float:
    if macro_rates.empty or "rate_type" not in macro_rates.columns:
        return fallback
    subset = macro_rates[macro_rates["rate_type"] == rate_type]
    if subset.empty:
        return fallback
    latest = subset.sort_values("as_of_date").tail(1)
    return float(latest["value"].iloc[0])


def _fx_rate(fx_rates: pd.DataFrame, base_currency: str, quote_currency: str) -> float:
    if base_currency == quote_currency:
        return 1.0
    if fx_rates.empty:
        return 1.0
    direct = fx_rates[
        (fx_rates["base_currency"] == base_currency) & (fx_rates["quote_currency"] == quote_currency)
    ]
    if not direct.empty:
        latest = direct.sort_values("as_of_date").tail(1)
        return float(latest["rate"].iloc[0])
    inverse = fx_rates[
        (fx_rates["base_currency"] == quote_currency) & (fx_rates["quote_currency"] == base_currency)
    ]
    if not inverse.empty:
        latest = inverse.sort_values("as_of_date").tail(1)
        rate = float(latest["rate"].iloc[0])
        return 1 / rate if rate else 1.0
    return 1.0
