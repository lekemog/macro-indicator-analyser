import numpy as np
import pandas as pd

from macro.analytics import (build_dashboard, claims_trend, recession_probability, regime, sahm_rule,
                             summarise_indicator, transform, yield_curve)
from macro.catalogue import BY_ID, CATALOGUE
from macro.fred import _parse
from macro.report import render_markdown


def monthly(values, start="2000-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_parse_fredgraph_csv_drops_missing():
    s = _parse("observation_date,DGS10\n2026-01-01,4.1\n2026-01-02,.\n2026-01-05,4.2\n", "DGS10")
    assert list(s.values) == [4.1, 4.2]


def test_yoy_transform():
    s = monthly(100 * 1.02 ** (np.arange(36) / 12))
    out = transform(BY_ID["CPIAUCSL"], s)
    assert abs(out.iloc[-1] - 2.0) < 1e-9


def test_sahm_rule_triggers_on_rising_unemployment():
    calm = sahm_rule(monthly([4.0] * 30))
    assert calm["value"] == 0 and not calm["triggered"]
    rising = sahm_rule(monthly([4.0] * 24 + [4.3, 4.6, 4.9, 5.2]))
    assert rising["triggered"]


def test_probit_matches_known_values():
    d = pd.Series(0.0, index=pd.bdate_range("2020-01-01", periods=400))
    assert abs(recession_probability(d)["value"] - 29.7) < 0.2     # Phi(-0.5333) ~ 29.7%
    d[:] = -1.0
    assert recession_probability(d)["triggered"]


def test_curve_uninversion_is_flagged_as_watch():
    idx = pd.bdate_range("2023-01-01", "2026-01-01")
    s = pd.Series(np.where(idx < "2025-06-01", -0.5, 0.4), index=idx)
    y = yield_curve(s)
    assert not y["triggered"] and y["watch"]


def test_claims_signal():
    w = pd.Series([200_000] * 60 + [260_000] * 6, index=pd.date_range("2024-01-06", periods=66, freq="W-SAT"))
    assert claims_trend(w)["triggered"]


def synthetic_data():
    n = 240
    t = np.arange(n)
    rng = np.random.default_rng(0)
    cyc = np.sin(t / 20)
    m = lambda v: monthly(v)
    d = pd.bdate_range("2006-01-02", periods=n * 21)
    data = {
        "INDPRO": m(100 * np.exp(np.cumsum(0.001 + 0.003 * cyc + rng.normal(0, .002, n)))),
        "PAYEMS": m(130_000 * np.exp(np.cumsum(0.001 + 0.001 * cyc))),
        "RSAFS": m(300_000 * np.exp(np.cumsum(0.003 + 0.002 * cyc))),
        "CPIAUCSL": m(200 * np.exp(np.cumsum(0.002 + 0.001 * np.cos(t / 15)))),
        "CPILFESL": m(200 * np.exp(np.cumsum(0.002 + 0.001 * np.cos(t / 15)))),
        "UNRATE": m(5 - cyc),
        "T10Y3M": pd.Series(1 + np.sin(np.arange(len(d)) / 300), index=d),
        "BAMLH0A0HYM2": pd.Series(4 + np.sin(np.arange(len(d)) / 200), index=d),
        "ICSA": pd.Series(220_000 + 10_000 * np.sin(np.arange(n * 4) / 30), index=pd.date_range("2006-01-07", periods=n * 4, freq="W-SAT")),
    }
    return data


def test_regime_classifies_by_direction():
    r = regime(synthetic_data())
    assert r["name"] in {"Goldilocks", "Reflation", "Stagflation risk", "Disinflationary slowdown"}
    last = r["trail"][-1]
    expect = {(True, False): "Goldilocks", (True, True): "Reflation", (False, True): "Stagflation risk", (False, False): "Disinflationary slowdown"}
    assert r["name"] == expect[(last["growth"] > 0, last["inflation"] > 0)]
    assert len(r["trail"]) == 24


def test_dashboard_and_report_build_from_partial_data():
    d = build_dashboard(synthetic_data())
    assert d["regime"] is not None
    assert len(d["signals"]) == 5
    assert {i["id"] for i in d["indicators"]} <= {c.id for c in CATALOGUE}
    md = render_markdown(d)
    assert "## Recession signals" in md and "Regime:" in md


def test_indicator_status_respects_direction():
    ind = BY_ID["UNRATE"]
    up = summarise_indicator(ind, monthly(list(np.linspace(3.5, 3.6, 120)) + [4.0, 4.4, 4.8, 5.2]))
    assert up["status"] == "deteriorating"
