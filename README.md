# macro-indicator-analyser

Automated macroeconomic and financial market analysis.

Pulls 21 US indicators from FRED (no API key needed), classifies the growth/inflation regime, runs five recession warning signals, and writes a plain-language report. A scheduled GitHub Action refreshes everything every Monday, commits the report, and publishes the dashboard to GitHub Pages.

![Macro Indicator Analyser screenshot](docs/screenshot.png)

**Latest report:** [`reports/latest.md`](reports/latest.md)

## Project authors

This project is a joint collaboration by:

- **Leke Mogaji** ([@lekemog](https://github.com/lekemog))
- **Alpha Matuluko** ([@matulukoalpha](https://github.com/matulukoalpha))

Both are credited as co-developers of the project.

## What it does

- **Indicators**: growth (GDP, industrial production, retail sales, housing starts, consumer sentiment), labour (payrolls, unemployment, jobless claims), inflation (CPI, core CPI, core PCE, 5y breakevens), rates and curve (fed funds, 2y, 10y, 10y–2y, 10y–3m) and credit/risk (high-yield spread, VIX, S&P 500, dollar). Each one gets its latest reading, 3- and 12-month change, a 10-year z-score and percentile, and an improving/deteriorating flag that knows which direction is good.
- **Regime map**: a growth composite (average rolling z-score of industrial production, payrolls and real retail sales, all y/y) against core CPI. The regime comes from the *direction* of each over six months, giving four quadrants: Goldilocks, Reflation, Stagflation risk, Disinflationary slowdown. The last 24 months are drawn as a trail.
- **Recession signals**
  - **Sahm rule**: 3-month average unemployment ≥ 0.5pp above its 12-month low.
  - **Yield curve**: 10y–3m inversion, plus a watch flag when the curve re-steepens after a sustained inversion.
  - **Probit recession probability**: P = Φ(−0.5333 − 0.6330 × spread), the Estrella–Mishkin form with NY Fed coefficients (an approximation, since the NY Fed uses bond-equivalent bill yields).
  - **Credit stress**: high-yield spread above 6pp, or widening 1.5pp in six months.
  - **Jobless claims**: 4-week average ≥ 20% above its 52-week low.
- **Automation**: `.github/workflows/weekly-report.yml` regenerates `reports/latest.md`, archives a dated copy, refreshes `web/data/dashboard.json` and deploys the static dashboard.

## Run it

```bash
pip install -r requirements.txt
uvicorn macro.api:app --reload        # live dashboard at http://localhost:8000
python -m macro summary               # one-screen summary in the terminal
python -m macro report                # writes reports/latest.md
python -m macro snapshot              # writes web/data/dashboard.json for the static site
```

FRED downloads are cached for 6 hours in `~/.cache/macro-indicator-analyser` (`MACRO_CACHE`, `MACRO_CACHE_TTL` to change), and a stale cache is used if FRED is unreachable.

### Hosting on GitHub Pages

In the repo settings, under **Pages → Build and deployment**, set the source to **GitHub Actions**, then run the *Weekly macro report* workflow once from the Actions tab. The frontend detects that there's no API and reads the snapshot instead.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/dashboard` | Indicators, signals, regime, overall risk |
| `GET` | `/api/series/{FRED_ID}?years=15` | Transformed history for one indicator |
| `GET` | `/api/report.md` | The markdown report |

## Project layout

```
macro/
  catalogue.py   indicator definitions (FRED id, transform, units, which direction is good)
  fred.py        downloader with on-disk cache
  analytics.py   transforms, z-scores, signals, regime classification
  report.py      markdown report
  api.py         FastAPI app, serves the frontend
web/             frontend (vanilla JS + Chart.js + hand-drawn SVG regime map)
reports/         generated reports
tests/           pytest suite on synthetic data, no network needed
```

Data: FRED, Federal Reserve Bank of St. Louis. Not investment advice.
