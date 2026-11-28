"""The indicators we track and how each one should be read."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Indicator:
    id: str            # FRED series id
    name: str
    group: str
    freq: str          # D, W, M, Q (native frequency)
    transform: str     # level | yoy | diff | qoq_ann | avg4
    units: str
    better: int        # +1 higher is healthier, -1 lower is healthier, 0 neither
    about: str


GROUPS = ["Growth", "Labour market", "Inflation", "Rates and curve", "Credit and risk"]

CATALOGUE: list[Indicator] = [
    Indicator("GDPC1", "Real GDP", "Growth", "Q", "qoq_ann", "% q/q annualised", 1, "Inflation-adjusted output, quarterly."),
    Indicator("INDPRO", "Industrial production", "Growth", "M", "yoy", "% y/y", 1, "Output of factories, mines and utilities."),
    Indicator("RSAFS", "Retail sales", "Growth", "M", "yoy", "% y/y", 1, "Nominal retail and food-service sales."),
    Indicator("HOUST", "Housing starts", "Growth", "M", "level", "k, annualised", 1, "New residential construction; an early-cycle indicator."),
    Indicator("UMCSENT", "Consumer sentiment", "Growth", "M", "level", "index", 1, "University of Michigan survey."),
    Indicator("PAYEMS", "Payrolls change", "Labour market", "M", "diff", "k jobs / month", 1, "Monthly change in non-farm employment."),
    Indicator("UNRATE", "Unemployment rate", "Labour market", "M", "level", "%", -1, "Share of the labour force without a job."),
    Indicator("ICSA", "Initial jobless claims", "Labour market", "W", "avg4", "k, 4-week avg", -1, "Weekly new unemployment claims, the most timely labour gauge."),
    Indicator("CPIAUCSL", "CPI inflation", "Inflation", "M", "yoy", "% y/y", 0, "Headline consumer prices."),
    Indicator("CPILFESL", "Core CPI inflation", "Inflation", "M", "yoy", "% y/y", 0, "CPI excluding food and energy."),
    Indicator("PCEPILFE", "Core PCE inflation", "Inflation", "M", "yoy", "% y/y", 0, "The Fed's preferred inflation measure."),
    Indicator("T5YIE", "5y breakeven inflation", "Inflation", "D", "level", "%", 0, "Market-implied inflation expectations from TIPS."),
    Indicator("FEDFUNDS", "Fed funds rate", "Rates and curve", "M", "level", "%", 0, "The policy rate."),
    Indicator("DGS2", "2-year Treasury yield", "Rates and curve", "D", "level", "%", 0, "Tracks expected policy over two years."),
    Indicator("DGS10", "10-year Treasury yield", "Rates and curve", "D", "level", "%", 0, "Long-term borrowing benchmark."),
    Indicator("T10Y2Y", "10y minus 2y spread", "Rates and curve", "D", "level", "pp", 1, "Negative means an inverted curve."),
    Indicator("T10Y3M", "10y minus 3m spread", "Rates and curve", "D", "level", "pp", 1, "The curve measure with the best recession track record."),
    Indicator("BAMLH0A0HYM2", "High-yield credit spread", "Credit and risk", "D", "level", "pp", -1, "Extra yield on junk bonds over Treasuries."),
    Indicator("VIXCLS", "VIX", "Credit and risk", "D", "level", "index", -1, "Implied volatility of the S&P 500."),
    Indicator("SP500", "S&P 500", "Credit and risk", "D", "yoy", "% y/y", 1, "US large-cap equities."),
    Indicator("DTWEXBGS", "Trade-weighted dollar", "Credit and risk", "D", "yoy", "% y/y", 0, "Broad US dollar index."),
]

BY_ID = {i.id: i for i in CATALOGUE}
