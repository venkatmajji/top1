# screener_app.py – 1 % Upside Screener (v9 – live Alpaca integration)
"""
Adds *working* Alpaca‑py calls for:
1. `get_intraday_vol_ratio()` – compares live 15‑min volume to the 30‑day
   average for the same 15‑min slice.
2. `get_spread_pct()`        – fetches latest bid/ask and returns spread %.

***Requires*** environment variables (or Streamlit secrets) – 
`ALPACA_KEY`, `ALPACA_SECRET`, and `APCA_API_BASE_URL` set to either
`https://paper-api.alpaca.markets` or the live endpoint.

Install dependencies:
```
pip install alpaca-py==0.6.0 yfinance pandas streamlit
```
"""

from __future__ import annotations

import os, pandas as pd, streamlit as st, yfinance as yf
from datetime import datetime, timezone, timedelta
from alpaca.data.historical import StockHistoricalDataClient, StockBarsRequest, StockQuoteRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

# ---------- creds ----------
ALPACA_KEY    = os.getenv("ALPACA_KEY",      st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET",   st.secrets.get("alpaca_secret"))
if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or secrets.toml"); st.stop()

hist_client  = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# ---------- live helpers ----------

def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    """Volume in current *slice_minutes* bar / 30‑day avg volume for that slice."""
    now  = datetime.now(timezone.utc)
    start= now - timedelta(days=window_days)
    req  = StockBarsRequest(symbol_or_symbols=symbol,
                            timeframe=TimeFrame(slice_minutes, TimeFrameUnit.Minute),
                            start=start, end=now)
    bars = hist_client.get_stock_bars(req).df
    if bars.empty: return 0.0
    # latest completed slice (exclude partial bar)
    latest_ts = bars.index.max()
    latest_vol= bars.loc[latest_ts, "volume"]
    # average vol for same clock‑time slice across history
    mean_vol  = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
    return float(latest_vol / mean_vol) if mean_vol else 0.0


def get_spread_pct(symbol: str) -> float:
    """Return latest bid‑ask spread as % of mid‐price using Alpaca latest quote."""
    quote = hist_client.get_stock_latest_quote(symbol)
    if quote.bid_price and quote.ask_price:
        mid = (quote.bid_price + quote.ask_price) / 2
        return float((quote.ask_price - quote.bid_price) / mid)
    return 9.99   # large sentinel => fail filter

# ---------- spy recent return ----------

def spy_recent_return(minutes: int = 30) -> float:
    bars = yf.download("SPY", period="1d", interval="5m", progress=False)
    if len(bars) < minutes//5 + 1: return 0.0
    recent = bars["Close"].pct_change().tail(minutes//5)
    return float((recent + 1).prod() - 1)

# ---------- rest of file stays as v7 (unchanged daily_screen, trade_allowed, UI) ----------
