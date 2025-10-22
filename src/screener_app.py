from __future__ import annotations

import os
import pandas as pd
import streamlit as st
import yfinance as yf
from datetime import datetime, timezone, timedelta
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.requests import StockQuotesRequest
from alpaca.data.timeframe import TimeFrame

# ---------- Alpaca Setup ----------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))
APCA_API_BASE_URL = os.getenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets/v2")

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or secrets.toml")
    st.stop()

client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# ---------- Technical Indicator Functions ----------
def ema(series, window):
    return EMAIndicator(series, window=window).ema_indicator()

def rsi(series):
    return RSIIndicator(series, window=14).rsi()

def macd_cross(series):
    macd_obj = MACD(series)
    macd_line = macd_obj.macd()
    signal = macd_obj.macd_signal()
    return macd_line.iloc[-1] > signal.iloc[-1]

def get_spread_pct(symbol):
    try:
        quote = client.get_stock_latest_quote(symbol)
        if quote and quote.bid_price and quote.ask_price:
            mid = (quote.bid_price + quote.ask_price) / 2
            return float((quote.ask_price - quote.bid_price) / mid)
    except Exception:
        pass
    return 9.99

def get_intraday_vol_ratio(symbol, window_days=30, slice_minutes=15):
    try:
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=window_days)
        req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame(slice_minutes, TimeFrame.Unit.Minute),
            start=start,
            end=now
        )
        bars = client.get_stock_bars(req).df
        if bars.empty:
            return 0.0
        latest_ts = bars.index.max()
        latest_vol = bars.loc[latest_ts, "volume"]
        mean_vol = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
        return float(latest_vol / mean_vol) if mean_vol else 0.0
    except Exception:
        return 0.0

# ---------- Screener ----------
def screen_stocks(symbols):
    results = []
    for sym in symbols:
        try:
            df = yf.download(sym, period="6mo", interval="1d", progress=False)
            if df.empty or "Close" not in df:
                continue

            close_s = df["Close"]
            price = float(close_s.iloc[-1])
            ema50_val = float(ema(close_s, 50).iloc[-1])
            ema200_val = float(ema(close_s, 200).iloc[-1])
            rsi_val = float(rsi(close_s).iloc[-1])
            macd_val = macd_cross(close_s)

            score = 0
            score += price > ema50_val > ema200_val
            score += rsi_val > 55
            score += macd_val

            recent_20 = df.tail(20)
            pct_up = (recent_20["Close"].pct_change() > 0.01).mean()
            score += pct_up > 0.3

            atr = df["High"].sub(df["Low"]).rolling(14).mean().div(df["Close"]).iloc[-1]
            score += atr > 0.02

            vol_ratio = get_intraday_vol_ratio(sym)
            score += vol_ratio > 1.5

            spread = get_spread_pct(sym)
            results.append({
                "Symbol": sym,
                "Score": score,
                "Price": f"{price:.2f}",
                "Vol×20": f"{vol_ratio:.1f}x",
                "%Up1%(20d)": f"{pct_up:.0%}",
                "ATR%": f"{atr:.1%}",
                "Spread%": f"{spread:.2%}"
            })

        except Exception as e:
            st.warning(f"⚠️ {sym} error: {e}")
            continue

    return pd.DataFrame(results).sort_values("Score", ascending=False)

# ---------- UI ----------
st.set_page_config(page_title="1% Screener", layout="wide")
st.title("📈 1Percent Stock Screener V11.0")

symbols = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "CRM", "ADBE"]

with st.spinner("🔍 Screening in progress..."):
    df = screen_stocks(symbols)

if df.empty:
    st.warning("No qualifying stocks found.")
else:
    st.dataframe(df, use_container_width=True)
