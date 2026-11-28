"""FRED download with an on-disk cache. Uses the public fredgraph CSV endpoint,
so no API key is needed."""
from __future__ import annotations

import io
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pandas as pd

CACHE_DIR = Path(os.environ.get("MACRO_CACHE", Path.home() / ".cache" / "macro-indicator-analyser"))
TTL_SECONDS = int(os.environ.get("MACRO_CACHE_TTL", 6 * 3600))
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={id}"


class FredError(RuntimeError):
    pass


def _parse(text: str, series_id: str) -> pd.Series:
    df = pd.read_csv(io.StringIO(text))
    if df.shape[1] < 2:
        raise FredError(f"Unexpected response for {series_id}")
    s = pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values,
                  index=pd.to_datetime(df.iloc[:, 0]), name=series_id).dropna()
    if s.empty:
        raise FredError(f"No data for {series_id}")
    return s


def fetch(series_id: str, client: httpx.Client | None = None, use_cache: bool = True) -> pd.Series:
    path = CACHE_DIR / f"{series_id}.csv"
    if use_cache and path.exists() and time.time() - path.stat().st_mtime < TTL_SECONDS:
        return _parse(path.read_text(), series_id)
    own = client is None
    client = client or httpx.Client(timeout=30, follow_redirects=True)
    try:
        r = client.get(URL.format(id=series_id))
        r.raise_for_status()
        s = _parse(r.text, series_id)
    except (httpx.HTTPError, FredError, ValueError) as exc:
        if path.exists():  # stale cache beats no data
            return _parse(path.read_text(), series_id)
        raise FredError(f"Couldn't download {series_id}: {exc}") from exc
    finally:
        if own:
            client.close()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(r.text)
    return s


def fetch_many(ids: list[str], use_cache: bool = True) -> tuple[dict[str, pd.Series], dict[str, str]]:
    data, errors = {}, {}
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        def one(i):
            try:
                return i, fetch(i, client, use_cache), None
            except FredError as exc:
                return i, None, str(exc)
        with ThreadPoolExecutor(max_workers=6) as pool:
            for i, s, err in pool.map(one, ids):
                if s is not None:
                    data[i] = s
                else:
                    errors[i] = err
    return data, errors
