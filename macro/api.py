"""HTTP API and frontend."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .analytics import transform
from .catalogue import BY_ID
from .fred import FredError, fetch
from .report import render_markdown
from .service import dashboard

app = FastAPI(title="Macro Indicator Analyser", version="1.0.0")
WEB = Path(__file__).resolve().parent.parent / "web"


@app.get("/api/dashboard")
def get_dashboard():
    return dashboard()


@app.get("/api/report.md", response_class=PlainTextResponse)
def get_report():
    return render_markdown(dashboard())


@app.get("/api/series/{series_id}")
def get_series(series_id: str, years: int = 10):
    ind = BY_ID.get(series_id.upper())
    if ind is None:
        raise HTTPException(404, f"Unknown series. Choose one of: {', '.join(BY_ID)}")
    try:
        s = transform(ind, fetch(ind.id))
    except FredError as exc:
        raise HTTPException(502, str(exc)) from exc
    s = s[s.index >= s.index[-1] - __import__("pandas").DateOffset(years=max(1, min(years, 80)))]
    return {"id": ind.id, "name": ind.name, "units": ind.units,
            "dates": [d.strftime("%Y-%m-%d") for d in s.index], "values": [round(float(v), 4) for v in s.values]}


if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
