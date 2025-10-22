# screener_app.py – 1% Upside Screener (v9 – Alpaca integration)

"""
Adds working Alpaca-py calls for:
1. get_intraday_vol_ratio() – compares live 15-min volume to the 30-day
   average for the same 15-min slice.
2. get_spread_pct() – fetches latest bid/ask and returns spread %.

Requires environment variables (or Streamlit secrets) – 
ALPACA_KEY, ALPACA_SECRET, and APCA_API_BASE_URL set to either
https://paper-api.alpaca.markets or the live endpoint.

Install:
pip install alpaca-py==0.6.0 yfinance pandas streamlit
"""

from __future__ import annotations
import os
from datetime import datetime, timezone, timedelta

import pandas as pd
import yfinance as yf
import streamlit as st

st.title("📈 1Percent Stock Screener")
st.write("Debug: App started running.")

from alpaca.data.historical.stock import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestQuoteRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

# ---------- Alpaca credentials ----------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))
APCA_API_BASE_URL = os.getenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets/v2")

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or .streamlit/secrets.toml")
    st.stop()

# Initialize Alpaca client
hist_client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# ---------- Live intraday volume comparison ----------
def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    """Volume in current *slice_minutes* bar / 30-day avg volume for that slice."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    try:
        req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame(slice_minutes, TimeFrameUnit.Minute),
            start=start,
            end=now,
        )
        bars = hist_client.get_stock_bars(req).df
        if bars.empty:
            return 0.0
        # Latest completed bar (not partial)
        latest_ts = bars.index.max()
        latest_vol = bars.loc[latest_ts, "volume"]
        # Mean volume for same time-of-day across days
        mean_vol = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
        return float(latest_vol / mean_vol) if mean_vol else 0.0
    except Exception as e:
        st.warning(f"{symbol} volume check failed: {e}")
        return 0.0

# ---------- Live bid/ask spread ----------
def get_spread_pct(symbol: str) -> float:
    """Return latest bid-ask spread as % of mid-price using Alpaca latest quote."""
    try:
        req = StockLatestQuoteRequest(symbol_or_symbols=symbol)
        quote = hist_client.get_stock_latest_quote(req)[symbol]
        if quote.bid_price and quote.ask_price:
            mid = (quote.bid_price + quote.ask_price) / 2
            return float((quote.ask_price - quote.bid_price) / mid)
        return 9.99  # fail filter
    except Exception as e:
        st.warning(f"{symbol} quote check failed: {e}")
        return 9.99

# ---------- Recent SPY move (context filter) ----------
def spy_recent_return(minutes: int = 30) -> float:
    bars = yf.download("SPY", period="1d", interval="5m", progress=False)
    if len(bars) < minutes // 5 + 1:
        return 0.0
    recent = bars["Close"].pct_change().tail(minutes // 5)
    return float((recent + 1).prod() - 1)
st.write("✅ End of script reached.")
