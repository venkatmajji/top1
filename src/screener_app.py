# screener_app.py – 1% Upside Screener (v10.8)
"""
This version includes:
- Alpaca API integration for intraday volume + spread
- Fixed Pandas Series ambiguity errors
- Replaced deprecated use_container_width with width='stretch'
- Streamlit UI for interactive screener display

Ensure you have set:
- ALPACA_KEY, ALPACA_SECRET, and APCA_API_BASE_URL (e.g., paper endpoint)

Dependencies:
  pip install streamlit yfinance pandas numpy alpaca-py
"""

from __future__ import annotations

import os, pandas as pd, numpy as np, streamlit as st, yfinance as yf
from datetime import datetime, timezone, timedelta
from ta.momentum import RSIIndicator
from ta.trend import MACD
from ta.volatility import AverageTrueRange
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestQuoteRequest
from alpaca.data.timeframe import TimeFrame

# ------------------------
# Config + Secrets
# ------------------------
st.set_page_config(page_title="1Percent Stock Screener", page_icon="📈")
st.title("1Percent Stock Screener")
st.caption("Debug: App started running.")

ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))
APCA_API_BASE_URL = os.getenv("APCA_API_BASE_URL", st.secrets.get("alpaca_url", "https://paper-api.alpaca.markets"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing. Add to environment or Streamlit secrets.")
    st.stop()

client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# ------------------------
# Alpaca Helpers
# ------------------------
def get_intraday_vol_ratio(symbol: str, slice_minutes: int = 15) -> float:
    try:
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=30)
        bars_req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame.Minute,
            start=start,
            end=now
        )
        df = client.get_stock_bars(bars_req).df
        if df.empty or symbol not in df.index.get_level_values(0):
            return 0.0
        df = df.xs(symbol)
        latest_time = df.index.max()
        latest_vol = df.loc[latest_time, "volume"]
        avg_vol = df.groupby(df.index.time)["volume"].mean().get(latest_time.time(), 1.0)
        return float(latest_vol / avg_vol)
    except Exception as e:
        st.warning(f"Alpaca volume error for {symbol}: {e}")
        return 0.0

def get_spread_pct(symbol: str) -> float:
    try:
        quote = client.get_stock_latest_quote(StockLatestQuoteRequest(symbol))
        q = quote[symbol]
        if q.bid_price and q.ask_price:
            mid = (q.bid_price + q.ask_price) / 2
            return (q.ask_price - q.bid_price) / mid if mid else 9.99
    except Exception as e:
        st.warning(f"Alpaca spread error for {symbol}: {e}")
    return 9.99

# ------------------------
# Screener Core Logic
# ------------------------
def fetch_yf_data(ticker: str) -> pd.DataFrame:
    df = yf.download(ticker, period="3mo", interval="1d", progress=False)
    return df if not df.empty else pd.DataFrame()

def score_stock(ticker: str) -> dict:
    try:
        df = fetch_yf_data(ticker)
        if df.empty or len(df) < 60:
            return {}

        close = df["Close"]
        price = float(close.iloc[-1])
        ema50 = close.ewm(span=50).mean().iloc[-1]
        ema200 = close.ewm(span=200).mean().iloc[-1]
        rsi = RSIIndicator(close).rsi().iloc[-1]
        macd = MACD(close).macd_diff().iloc[-1]
        atr = AverageTrueRange(df["High"], df["Low"], close).average_true_range().iloc[-1]

        pct_up_1 = (df["Close"].pct_change() > 0.01).rolling(20).sum().iloc[-1] / 20
        vol_mult = df["Volume"].iloc[-1] / df["Volume"].rolling(20).mean().iloc[-1]

        score = sum([
            price > ema50 > ema200,
            rsi > 55,
            macd > 0,
            vol_mult > 1.5,
            pct_up_1 > 0.3,
            atr / price > 0.02
        ])

        return {
            "Ticker": ticker,
            "Price": round(price, 2),
            "Score": score,
            "RSI": int(rsi),
            "Volx20": round(vol_mult, 2),
            "%Up1%(20d)": f"{int(pct_up_1 * 100)}%",
            "ATR%": f"{round((atr/price)*100, 2)}%",
            "Spread%": f"{round(get_spread_pct(ticker)*100, 2)}%"
        }
    except Exception as e:
        st.warning(f"{ticker} error: {e}")
        return {}

# ------------------------
# Main App
# ------------------------
TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "CRM", "ADBE"]
st.markdown("### Top Candidates (Score ≥ 3)")

results = [score_stock(t) for t in TICKERS]
filtered = [r for r in results if r and r["Score"] >= 3]
df = pd.DataFrame(filtered).sort_values("Score", ascending=False)

if not df.empty:
    st.dataframe(df.reset_index(drop=True), width="stretch")
else:
    st.info("No qualifying stocks found.")

st.success("End of script reached.")
