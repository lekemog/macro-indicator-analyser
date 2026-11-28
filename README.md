# Macroeconomic Indicator Analyser

**Automated economic monitoring, regime classification and recession risk analysis.**

Developed collaboratively by [Leke Mogaji](https://github.com/lekemog), [Alpha Matuluko](https://github.com/matulukoalpha) and Ambrose.

We wanted to make it easier to follow the macroeconomic environment without having to check dozens of releases and charts individually. The aim is to bring economic data together, understand how conditions are changing and identify indicators that may be worth investigating further.

The platform collects 21 US economic and financial indicators from FRED, classifies the growth and inflation regime, monitors recession warning signals and generates a weekly report.

![Macroeconomic dashboard](docs/screenshot.png)

**Latest generated report:** [Weekly macroeconomic report](reports/latest.md)

## Indicator coverage

| Category | Indicators |
| --- | --- |
| Growth | GDP, industrial production, retail sales, housing starts, consumer sentiment |
| Labour | Payrolls, unemployment, initial jobless claims |
| Inflation | CPI, core CPI, core PCE, five-year breakeven inflation |
| Rates | Fed funds rate, two-year and ten-year yields, 10y–2y and 10y–3m spreads |
| Credit and markets | High-yield credit spread, VIX, S&P 500, US dollar |

For each indicator, we calculate its latest reading, three- and twelve-month changes, ten-year z-score and percentile, and a direction-aware improving/deteriorating flag.

## Economic regime model

We combine year-on-year industrial production, payrolls and real retail sales using their rolling z-scores to construct a growth composite. We then compare its direction over six months with the direction of core CPI.

| Growth | Inflation | Regime |
| --- | --- | --- |
| Rising | Falling | Goldilocks |
| Rising | Rising | Reflation |
| Falling | Rising | Stagflation risk |
| Falling | Falling | Disinflationary slowdown |

The dashboard plots the last 24 months of regime history. This helps us see how the economy has moved between different environments rather than relying solely on the latest data release.

## Recession risk indicators

We track five signals rather than relying on any one measure.

| Signal | Current methodology |
| --- | --- |
| Sahm rule | Three-month average unemployment rises at least 0.5 percentage points above its prior 12-month low. |
| Yield curve | 10y–3m inversion and re-steepening following a sustained inversion. |
| Probit model | Approximate Estrella–Mishkin specification: Φ(−0.5333 − 0.6330 × spread). |
| Credit stress | High-yield spread exceeds 6 percentage points or widens by 1.5 points in six months. |
| Jobless claims | Four-week average is at least 20% above its 52-week low. |

The probit calculation uses an approximation to the New York Fed methodology; it is not an official New York Fed probability forecast.

## Getting started

```bash
git clone https://github.com/lekemog/macro-indicator-analyser.git
cd macro-indicator-analyser
pip install -r requirements.txt
uvicorn macro.api:app --reload
```

Open [localhost:8000](http://localhost:8000). FRED data can be downloaded without an API key.

### Command line

```bash
python -m macro summary
python -m macro report
python -m macro snapshot
```

Downloads are cached for six hours in `~/.cache/macro-indicator-analyser`. Set `MACRO_CACHE` or `MACRO_CACHE_TTL` to change this behaviour. A stale cache can be used if FRED is temporarily unavailable.

## Weekly automation

The workflow at `.github/workflows/weekly-report.yml` is configured to run on Mondays, regenerate the latest report, archive a dated copy, refresh the dashboard snapshot and deploy the static site.

To enable hosting, set **Settings → Pages → Build and deployment → GitHub Actions** and run the *Weekly macro report* workflow. The frontend uses the snapshot when an API is unavailable.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/dashboard` | Indicators, recession signals and regime classification. |
| GET | `/api/series/{FRED_ID}?years=15` | Transformed historical series. |
| GET | `/api/report.md` | Generated markdown report. |

## Repository structure

```text
macro/
  catalogue.py   Indicator definitions and transformations
  fred.py        FRED downloader and cache
  analytics.py   Statistical analysis and regime model
  report.py      Report generation
  api.py         FastAPI backend
web/             Dashboard (JavaScript, Chart.js and SVG)
reports/         Generated reports
tests/           Offline tests using synthetic data
```

## Limitations and next steps

The current model focuses on the United States. The thresholds are heuristics, and economic series can be revised after publication. A historical regime chart based on revised data should not be treated as a real-time backtest.

We would like to extend coverage to the UK and euro area, incorporate economic release surprises and investigate how rates, FX and equity markets behave across regimes using point-in-time data.

Data source: [FRED — Federal Reserve Bank of St. Louis](https://fred.stlouisfed.org/). This project is for research and education, not investment advice.
