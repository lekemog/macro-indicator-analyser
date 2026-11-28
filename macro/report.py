"""Plain-language markdown report generated from the dashboard."""
from __future__ import annotations

from datetime import datetime, timezone


def _period(i: dict) -> str:
    d = datetime.strptime(i["date"], "%Y-%m-%d")
    if i["freq"] == "Q":
        return f"Q{(d.month - 1) // 3 + 1} {d.year}"
    if i["freq"] == "M":
        return d.strftime("%b %Y")
    return d.strftime("%d %b %Y")


def _fmt(v: float | None, units: str) -> str:
    if v is None:
        return "–"
    if units.startswith("%") or units == "%":
        return f"{v:.1f}%"
    if units == "pp":
        return f"{v:.2f}pp"
    if units.startswith("k"):
        return f"{v:,.0f}k"
    return f"{v:,.1f}"


def _chg(v: float | None, units: str) -> str:
    if v is None:
        return "–"
    if "%" in units or units == "pp":
        return f"{v:+.2f}pp"
    if units.startswith("k"):
        return f"{v:+,.0f}k"
    return f"{v:+,.1f}"


def render_markdown(d: dict) -> str:
    gen = datetime.now(timezone.utc).strftime("%d %B %Y")
    by = {i["id"]: i for i in d["indicators"]}
    r, risk = d.get("regime"), d["risk"]
    lines = [f"# US macro report, {gen}", "", f"Latest data point: {d['as_of']}. Source: FRED, Federal Reserve Bank of St. Louis.", ""]

    lines += ["## Summary", ""]
    if r:
        lines.append(f"- **Regime: {r['name']}.** {r['description']} ({r['months_in_regime']} month(s) in this quadrant as of {r['date']}.)")
    lines.append(f"- **Recession risk: {risk['level']}.** {risk['flags']} of {risk['total']} warning signals triggered, {risk['watch']} on watch.")
    if "CPILFESL" in by and "FEDFUNDS" in by:
        real = by["FEDFUNDS"]["value"] - by["CPILFESL"]["value"]
        stance = "restrictive" if real > 1 else "roughly neutral" if real > -0.5 else "accommodative"
        lines.append(f"- **Policy:** fed funds {by['FEDFUNDS']['value']:.2f}% against core CPI of {by['CPILFESL']['value']:.1f}% "
                     f"gives a real policy rate of {real:+.2f}pp, which reads as {stance}.")
    movers = sorted([i for i in d["indicators"] if i["status"] in ("improving", "deteriorating") and i["z"] is not None],
                    key=lambda i: -abs(i["z"]))[:3]
    if movers:
        lines.append("- **Notable:** " + "; ".join(
            f"{i['name']} {i['status']} ({_fmt(i['value'], i['units'])}, {_chg(i['change_3m'], i['units'])} over 3 months)" for i in movers) + ".")
    lines.append("")

    lines += ["## Recession signals", "", "| Signal | Reading | Status |", "| --- | --- | --- |"]
    for s in d["signals"]:
        status = "Triggered" if s["triggered"] else "Watch" if s["watch"] else "Clear"
        val = f"{s['value']}{'%' if s['units'].startswith('%') else ' ' + s['units']}"
        lines.append(f"| {s['name']} | {val} | {status} |")
    lines.append("")
    for s in d["signals"]:
        lines.append(f"- *{s['name']}*: {s['detail']}")
    lines.append("")

    groups: dict[str, list] = {}
    for i in d["indicators"]:
        groups.setdefault(i["group"], []).append(i)
    lines += ["## Indicators", ""]
    for g, items in groups.items():
        lines += [f"### {g}", "", "| Indicator | Latest | Period | 3m change | 12m change | 10y z-score |", "| --- | --- | --- | --- | --- | --- |"]
        for i in items:
            z = "–" if i["z"] is None else f"{i['z']:+.2f}"
            lines.append(f"| [{i['name']}]({i['source']}) | {_fmt(i['value'], i['units'])} | {_period(i)} | "
                         f"{_chg(i['change_3m'], i['units'])} | {_chg(i['change_12m'], i['units'])} | {z} |")
        lines.append("")
    if r:
        lines += ["## Method", "", f"Regime: {r['method']}", "",
                  "z-scores compare the latest reading with the trailing 10 years of monthly data.", ""]
    if d.get("errors"):
        lines += ["## Data issues", ""] + [f"- {k}: {v}" for k, v in d["errors"].items()] + [""]
    lines.append("_Generated automatically. Not investment advice._")
    return "\n".join(lines)
