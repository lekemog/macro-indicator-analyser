"""Transforms, indicator summaries, recession signals and regime classification."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .catalogue import BY_ID, CATALOGUE, Indicator

ZWINDOW_YEARS = 10


# --------------------------------------------------------------------------- transforms
def to_monthly(s: pd.Series, how: str = "mean") -> pd.Series:
    s = s.sort_index()
    m = s.resample("MS").mean() if how == "mean" else s.resample("MS").last()
    return m.dropna()


def transform(ind: Indicator, raw: pd.Series) -> pd.Series:
    """Native-frequency series in the indicator's display units."""
    s = raw.sort_index()
    t = ind.transform
    if t == "level":
        out = s
    elif t == "avg4":
        out = s.rolling(4).mean()
    elif t == "diff":
        out = s.diff()
    elif t == "qoq_ann":
        out = ((s / s.shift(1)) ** 4 - 1) * 100
    elif t == "yoy":
        if ind.freq in ("M", "Q"):
            lag = 12 if ind.freq == "M" else 4
            out = (s / s.shift(lag) - 1) * 100
        else:
            m = to_monthly(s)
            out = (m / m.shift(12) - 1) * 100
    else:
        raise ValueError(t)
    if ind.id in ("ICSA",):
        out = out / 1000
    return out.dropna()


def annualised_3m(level: pd.Series) -> pd.Series:
    """3-month annualised % change of a monthly index (inflation momentum)."""
    return ((level / level.shift(3)) ** 4 - 1) * 100


def zscore_latest(s: pd.Series) -> tuple[float | None, float | None]:
    """z-score and percentile of the latest value vs the trailing window."""
    if s.empty:
        return None, None
    hist = s[s.index >= s.index[-1] - pd.DateOffset(years=ZWINDOW_YEARS)]
    if len(hist) < 8 or hist.std() == 0:
        return None, None
    z = (hist.iloc[-1] - hist.mean()) / hist.std()
    pct = (hist < hist.iloc[-1]).mean()
    return float(z), float(pct)


def _value_at(s: pd.Series, when: pd.Timestamp) -> float | None:
    prior = s[s.index <= when]
    return None if prior.empty else float(prior.iloc[-1])


def _clean(x: float | None, nd: int = 2):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else round(float(x), nd)


def summarise_indicator(ind: Indicator, raw: pd.Series) -> dict:
    s = transform(ind, raw)
    last_date = s.index[-1]
    latest = float(s.iloc[-1])
    ago3, ago12 = _value_at(s, last_date - pd.DateOffset(months=3)), _value_at(s, last_date - pd.DateOffset(years=1))
    monthly = to_monthly(s, "last") if ind.freq in ("D", "W") else s
    z, pct = zscore_latest(monthly)
    spark = monthly[monthly.index >= last_date - pd.DateOffset(years=3)]
    ch3 = None if ago3 is None else latest - ago3
    status = None
    if ind.better and ch3 is not None:
        scale = monthly.diff(3).std() if len(monthly) > 12 else None
        if scale and abs(ch3) > 0.25 * scale:
            status = "improving" if np.sign(ch3) == ind.better else "deteriorating"
        else:
            status = "stable"
    return {
        "id": ind.id, "name": ind.name, "group": ind.group, "units": ind.units, "about": ind.about,
        "better": ind.better,
        # daily series shown as y/y are computed on monthly averages, so report a monthly period
        "freq": "M" if ind.transform == "yoy" and ind.freq in ("D", "W") else ind.freq,
        "date": last_date.strftime("%Y-%m-%d"),
        "value": _clean(latest), "change_3m": _clean(ch3), "change_12m": _clean(None if ago12 is None else latest - ago12),
        "z": _clean(z), "percentile": _clean(pct, 3), "status": status,
        "spark": {"dates": [d.strftime("%Y-%m") for d in spark.index], "values": [_clean(v, 3) for v in spark.values]},
        "source": f"https://fred.stlouisfed.org/series/{ind.id}",
    }


# --------------------------------------------------------------------------- signals
def _norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def sahm_rule(unrate: pd.Series) -> dict:
    """Sahm (2019): 3m avg unemployment minus its low over the prior 12 months >= 0.5pp."""
    u3 = unrate.rolling(3).mean()
    gap = u3 - u3.rolling(13).min()  # current 3m avg vs low over it and the prior 12 months
    gap = gap.dropna()
    v = float(gap.iloc[-1])
    return {"id": "sahm", "name": "Sahm rule", "value": round(v, 2), "threshold": 0.5, "units": "pp",
            "triggered": v >= 0.5, "watch": 0.3 <= v < 0.5, "date": gap.index[-1].strftime("%Y-%m-%d"),
            "detail": f"3-month average unemployment is {v:.2f}pp above its 12-month low. The rule triggers at 0.50pp.",
            "history": {"dates": [d.strftime("%Y-%m") for d in gap.index[-60:]], "values": [round(x, 3) for x in gap.values[-60:]]}}


def yield_curve(spread_d: pd.Series) -> dict:
    """10y-3m spread: inversion status, how long, and whether it has recently un-inverted
    (historically recessions tend to start after the curve re-steepens)."""
    m = to_monthly(spread_d)
    v = float(spread_d.iloc[-1])
    inverted = m < 0
    run = 0
    for x in inverted[::-1]:
        if not x:
            break
        run += 1
    months_inverted_24 = int(inverted.iloc[-24:].sum())
    uninverted = (not inverted.iloc[-1]) and months_inverted_24 >= 3
    if v < 0:
        detail = f"Inverted for {run} month(s). Inversions have preceded every US recession since the late 1960s."
    elif uninverted:
        detail = (f"Positive again after {months_inverted_24} inverted months in the last two years. "
                  "Historically the curve has often re-steepened shortly before recessions began.")
    else:
        detail = "Not inverted, and no sustained inversion in the last two years."
    return {"id": "curve", "name": "Yield curve (10y − 3m)", "value": round(v, 2), "threshold": 0.0, "units": "pp",
            "triggered": v < 0, "watch": uninverted, "date": spread_d.index[-1].strftime("%Y-%m-%d"), "detail": detail,
            "history": {"dates": [d.strftime("%Y-%m") for d in m.index[-60:]], "values": [round(x, 3) for x in m.values[-60:]]}}


def recession_probability(spread_d: pd.Series) -> dict:
    """Probit on the monthly-average 10y-3m spread, in the style of Estrella-Mishkin / the
    NY Fed model: P(recession in 12 months) = Phi(-0.5333 - 0.6330 * spread).
    The NY Fed uses the 3-month bond-equivalent bill yield, so treat this as an approximation."""
    m = to_monthly(spread_d)
    prob = m.apply(lambda s: _norm_cdf(-0.5333 - 0.6330 * s))
    p = float(prob.iloc[-1])
    return {"id": "probit", "name": "Recession probability, 12 months ahead", "value": round(p * 100, 1), "units": "%",
            "threshold": 30.0, "triggered": p >= 0.30, "watch": 0.2 <= p < 0.3, "date": m.index[-1].strftime("%Y-%m-%d"),
            "detail": "Yield-curve probit model (Estrella–Mishkin form, NY Fed coefficients). Above 30% has historically been a reliable warning.",
            "history": {"dates": [d.strftime("%Y-%m") for d in prob.index[-60:]], "values": [round(x * 100, 2) for x in prob.values[-60:]]}}


def credit_stress(hy_d: pd.Series) -> dict:
    m = to_monthly(hy_d)
    v = float(hy_d.iloc[-1])
    ch6 = v - float(m.iloc[-7]) if len(m) > 7 else 0.0
    z, _ = zscore_latest(m)
    trig = ch6 >= 1.5 or v >= 6.0
    return {"id": "credit", "name": "Credit stress", "value": round(v, 2), "units": "pp", "threshold": 6.0,
            "triggered": trig, "watch": (not trig) and ch6 >= 0.75, "date": hy_d.index[-1].strftime("%Y-%m-%d"),
            "detail": f"High-yield spread {v:.2f}pp, {ch6:+.2f}pp over six months. Stress flag: above 6pp or widening 1.5pp in six months.",
            "history": {"dates": [d.strftime("%Y-%m") for d in m.index[-60:]], "values": [round(x, 3) for x in m.values[-60:]]}}


def claims_trend(icsa_w: pd.Series) -> dict:
    a4 = icsa_w.rolling(4).mean().dropna()
    low = a4.iloc[-52:].min()
    rise = float(a4.iloc[-1] / low - 1)
    m = to_monthly(a4) / 1000
    return {"id": "claims", "name": "Jobless claims trend", "value": round(rise * 100, 1), "units": "% above 52-week low",
            "threshold": 20.0, "triggered": rise >= 0.20, "watch": 0.10 <= rise < 0.20, "date": a4.index[-1].strftime("%Y-%m-%d"),
            "detail": f"4-week average claims are {rise:.0%} above their 52-week low. A rise of 20% or more has tended to accompany recessions.",
            "history": {"dates": [d.strftime("%Y-%m") for d in m.index[-60:]], "values": [round(x, 1) for x in m.values[-60:]]}}


# --------------------------------------------------------------------------- regime
REGIMES = {
    (True, False): ("Goldilocks", "Growth picking up while inflation cools."),
    (True, True): ("Reflation", "Growth and inflation both accelerating."),
    (False, True): ("Stagflation risk", "Growth slowing while inflation accelerates."),
    (False, False): ("Disinflationary slowdown", "Growth and inflation both cooling."),
}


def growth_composite(data: dict[str, pd.Series]) -> pd.Series:
    """Average z-score of monthly growth gauges (industrial production y/y, payroll growth y/y,
    real retail sales y/y), z-scored over a trailing 10-year window."""
    parts = []
    ip = (data["INDPRO"] / data["INDPRO"].shift(12) - 1) * 100
    parts.append(ip)
    pay = (data["PAYEMS"] / data["PAYEMS"].shift(12) - 1) * 100
    parts.append(pay)
    cpi = data["CPIAUCSL"]
    real_rs = (data["RSAFS"] / data["RSAFS"].shift(12) - 1) * 100 - ((cpi / cpi.shift(12) - 1) * 100).reindex(data["RSAFS"].index)
    parts.append(real_rs)
    z = []
    for p in parts:
        p = p.dropna()
        mu = p.rolling(120, min_periods=60).mean()
        sd = p.rolling(120, min_periods=60).std()
        z.append(((p - mu) / sd).rename(None))
    return pd.concat(z, axis=1, sort=True).mean(axis=1, skipna=False).dropna()


def regime(data: dict[str, pd.Series], trail_months: int = 24, lookback: int = 6) -> dict:
    """Classify by *direction*: 6-month change in the growth composite (x) and in core CPI y/y (y)."""
    g = growth_composite(data)
    core = data["CPILFESL"]
    infl = ((core / core.shift(12) - 1) * 100).dropna()
    gx = (g - g.shift(lookback)).dropna()
    iy = (infl - infl.shift(lookback)).dropna()
    both = pd.concat([gx.rename("growth"), iy.rename("inflation"), g.rename("level"), infl.rename("core")], axis=1, sort=True).dropna()
    trail = both.iloc[-trail_months:]
    last = trail.iloc[-1]
    key = (bool(last.growth > 0), bool(last.inflation > 0))
    name, desc = REGIMES[key]
    # How long have we been in this quadrant?
    same = 0
    for _, r in both[::-1].iterrows():
        if (r.growth > 0, r.inflation > 0) != key:
            break
        same += 1
    return {
        "name": name, "description": desc, "months_in_regime": same,
        "date": trail.index[-1].strftime("%Y-%m"),
        "growth_momentum": round(float(last.growth), 3), "inflation_momentum": round(float(last.inflation), 3),
        "growth_level_z": round(float(last.level), 3), "core_inflation": round(float(last.core), 2),
        "trail": [{"date": d.strftime("%Y-%m"), "growth": round(float(r.growth), 3), "inflation": round(float(r.inflation), 3)}
                  for d, r in trail.iterrows()],
        "method": (f"x = {lookback}-month change in a growth composite (average z-score of industrial production, payrolls "
                   f"and real retail sales, all y/y); y = {lookback}-month change in core CPI y/y (pp)."),
    }


# --------------------------------------------------------------------------- dashboard
def build_dashboard(data: dict[str, pd.Series], errors: dict[str, str] | None = None) -> dict:
    indicators = []
    for ind in CATALOGUE:
        if ind.id in data:
            try:
                indicators.append(summarise_indicator(ind, data[ind.id]))
            except Exception as exc:  # pragma: no cover - keep the rest of the dashboard alive
                (errors := errors or {})[ind.id] = str(exc)
    signals = []
    for fn, need in ((sahm_rule, "UNRATE"), (yield_curve, "T10Y3M"), (recession_probability, "T10Y3M"),
                     (credit_stress, "BAMLH0A0HYM2"), (claims_trend, "ICSA")):
        if need in data:
            signals.append(fn(data[need]))
    reg = None
    if all(k in data for k in ("INDPRO", "PAYEMS", "RSAFS", "CPIAUCSL", "CPILFESL")):
        reg = regime(data)
    flags = sum(s["triggered"] for s in signals)
    watches = sum(bool(s["watch"]) for s in signals)
    latest = max((i["date"] for i in indicators), default=None)
    return {
        "as_of": latest,
        "indicators": indicators,
        "signals": signals,
        "risk": {"flags": flags, "watch": watches, "total": len(signals),
                 "level": "high" if flags >= 3 else "elevated" if flags >= 1 or watches >= 2 else "low"},
        "regime": reg,
        "errors": errors or {},
    }


def ids_needed() -> list[str]:
    return [i.id for i in CATALOGUE]


__all__ = ["build_dashboard", "ids_needed", "BY_ID"]
