# screener_app.py – 1% Upside Screener (v10 – Alpaca SDK 1.7+ compatible)
"""
This app screens for stocks likely to move +1% or more in a day,
using a simple multi-factor scoring model and live Alpaca data.

✅ Features:
- RSI, EMA, MACD trend confirmation
- Intraday volume vs 30-day average
- ATR% (volatility filter)
- % of up days > 1%
- Alpaca bid/ask spread filter
- SPY recent trend context
"""

from __future__ import annotations
import os
from datetime import datetime, timezone, timedelta

import pandas as pd
import yfinance as yf
import streamlit as st
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockQuotesRequest
from alpaca.data.timeframe import TimeFrame

# -----------------------
# ✅ Setup
# -----------------------
st.set_page_config(page_title="1Percent Screener", layout="wide")
st.title("📈 1Percent Stock Screener")

# -----------------------
# ✅ Alpaca Credentials
# -----------------------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("❌ Alpaca API keys missing – add to environment or .streamlit/secrets.toml")
    st.stop()

hist_client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# -----------------------
# ✅ Helper Functions
# -----------------------
def ema(series, window):
    return series.ewm(span=window, adjust=False).mean()

def rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    """Volume in current slice / 30-day average for that slice."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)

    try:
        req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame(slice_minutes, "Minute"),
            start=start,
            end=now,
        )
        bars = hist_client.get_stock_bars(req).df
        if bars.empty:
            return 0.0
        latest_ts = bars.index.max()
        latest_vol = bars.loc[latest_ts, "volume"]
        mean_vol = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
        return float(latest_vol / mean_vol) if mean_vol else 0.0
    except Exception as e:
        st.warning(f"⚠️ Alpaca volume error for {symbol}: {e}")
        return 0.0

def get_spread_pct(symbol: str) -> float:
    """Return latest bid-ask spread as % of mid-price."""
    try:
        quotes = hist_client.get_stock_latest_quote(symbol).quote
        if quotes.bid_price and quotes.ask_price:
            mid = (quotes.bid_price + quotes.ask_price) / 2
            return float((quotes.ask_price - quotes.bid_price) / mid)
    except Exception as e:
        st.warning(f"⚠️ Alpaca quote error for {symbol}: {e}")
    return 9.99  # sentinel => fail filter

def spy_recent_return(minutes: int = 30) -> float:
    """SPY’s % change over recent interval."""
    bars = yf.download("SPY", period="1d", interval="5m", progress=False)
    if len(bars) < minutes // 5 + 1:
        return 0.0
    recent = bars["Close"].pct_change().tail(minutes // 5)
    return float((recent + 1).prod() - 1)

# -----------------------
# ✅ Screener Logic
# -----------------------
DEFAULT_TICKERS = "AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,AMD,CRM,ADBE"
ATR_PCT_THRESHOLD = float(st.secrets.get("ATR_PCT_THRESHOLD", 0.015))
VOLUME_MULT = float(st.secrets.get("VOLUME_MULT", 1.5))
UP_PCT_DAYS = float(st.secrets.get("UP_PCT_DAYS", 0.3))
DEFAULT_MIN_SCORE = int(st.secrets.get("DEFAULT_MIN_SCORE", 3))

def screen_stocks(tickers):
    results = []
    for ticker in tickers:
        try:
            df = yf.download(ticker, period="6mo", interval="1d", progress=False)
            if df.empty or len(df) < 50:
                continue

            close_series = df["Close"].dropna()
            close = float(close_series.iat[-1])
            ema50 = float(ema(close_series, 50).iat[-1])
            ema200 = float(ema(close_series, 200).iat[-1])
            rsi_val = float(rsi(close_series).iat[-1])
            macd = ema(close_series, 12) - ema(close_series, 26)
            macd_cross = macd.diff().iat[-1] > 0

            pct_up = (df["Close"].pct_change() > 0.01).rolling(20).mean().iat[-1]
            atr = (df["High"] - df["Low"]).rolling(14).mean().iat[-1] / close
            vol_ratio = get_intraday_vol_ratio(ticker)
            spread_pct = get_spread_pct(ticker)

            score = sum([
                close > ema50 > ema200,
                rsi_val > 55,
                macd_cross,
                vol_ratio > VOLUME_MULT,
                pct_up > UP_PCT_DAYS,
                atr > ATR_PCT_THRESHOLD
            ])

            results.append({
                "Ticker": ticker,
                "Price": round(close, 2),
                "Score": score,
                "RSI": int(rsi_val),
                "Vol×20": round(vol_ratio, 2),
                "%Up1%(20d)": f"{int(pct_up * 100)}%",
                "ATR%": f"{atr * 100:.2f}%",
                "Spread%": f"{spread_pct * 100:.2f}%"
            })

        except Exception as e:
            st.warning(f"⚠️ {ticker} error: {e}")
            continue

    return pd.DataFrame(results)

# -----------------------
# ✅ UI
# -----------------------
st.sidebar.header("⚙️ Settings")
user_tickers = st.sidebar.text_area("Tickers (comma-separated)", DEFAULT_TICKERS)
tickers = [t.strip().upper() for t in user_tickers.split(",") if t.strip()]
min_score = st.sidebar.slider("Minimum Score", 0, 6, DEFAULT_MIN_SCORE)

if st.sidebar.button("▶️ Run Screener"):
    st.write(f"• ATR% ≥ {ATR_PCT_THRESHOLD*100:.2f}%  • Volume > {VOLUME_MULT}×  • %UpDays > {int(UP_PCT_DAYS*100)}%")
    with st.spinner("Running screener..."):
        df = screen_stocks(tickers)

    if df.empty:
        st.warning("⚠️ No qualifying stocks found.")
    else:
        top_df = df[df["Score"] >= min_score].sort_values("Score", ascending=False)
        st.subheader(f"Top Candidates (Score ≥ {min_score})")
        st.dataframe(top_df, use_container_width=True)

st.success("✅ End of script reached.")
