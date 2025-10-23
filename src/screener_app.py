# screener_app.py – 1% Upside Screener (final debugged version)

import os
import pandas as pd
import streamlit as st
import yfinance as yf
from datetime import datetime, timedelta
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator

# ---------------------- Streamlit Config ----------------------
st.set_page_config(page_title="1% Daily Screener", layout="centered")
st.title("1% Daily Screener")

# ---------------------- Ticker Input ----------------------
symbols = st.text_area(
    "Enter comma-separated tickers:",
    value="AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,AMD,CRM,ADBE"
).upper().split(",")

# ---------------------- Parameters ----------------------
MIN_SCORE = 3
ATR_PCT_THRESHOLD = 0.02
VOLUME_MULT = 1.5
UP_PCT_DAYS = 0.3

# ---------------------- Screener Logic ----------------------
def score_stock(symbol):
    try:
        df = yf.download(symbol, period="60d", interval="1d", progress=False)
        if df.empty or len(df) < 50:
            raise ValueError("Insufficient data")

        close = df["Close"]
        volume = df["Volume"]

        price = float(close.iloc[-1])
        ema50 = float(EMAIndicator(close, window=50).ema_indicator().iloc[-1])
        ema200 = float(EMAIndicator(close, window=200).ema_indicator().iloc[-1])
        rsi_val = float(RSIIndicator(close).rsi().iloc[-1])
        macd_line = MACD(close).macd()
        macd_signal = MACD(close).macd_signal()

        macd_cross = macd_line.iloc[-1] > macd_signal.iloc[-1]

        avg_vol = volume.rolling(20).mean()
        vol_ratio = float(volume.iloc[-1] / avg_vol.iloc[-1])

        pct_up_1 = (df["Close"].pct_change() > 0.01).rolling(20).mean().iloc[-1]

        atr = df["High"] - df["Low"]
        atr_pct = float(atr.rolling(14).mean().iloc[-1] / price)

        score = sum([
            price > ema50 > ema200,
            rsi_val > 55,
            macd_cross,
            vol_ratio > VOLUME_MULT,
            pct_up_1 > UP_PCT_DAYS,
            atr_pct > ATR_PCT_THRESHOLD
        ])

        return {
            "Symbol": symbol,
            "Score": score,
            "Price": f"{price:.2f}",
            "Vol×20": f"{vol_ratio:.1f}x",
            "%Up1%(20d)": f"{pct_up_1 * 100:.0f}%",
            "ATR%": f"{atr_pct * 100:.1f}%"
        }

    except Exception as e:
        st.warning(f"⚠️ {symbol} error: {e}")
        return None

# ---------------------- Run Screener ----------------------
def screen_stocks(symbols):
    results = []
    for symbol in symbols:
        result = score_stock(symbol.strip())
        if result and result["Score"] >= MIN_SCORE:
            results.append(result)

    if results:
        return pd.DataFrame(results).sort_values("Score", ascending=False)
    else:
        return pd.DataFrame()

# ---------------------- Display ----------------------
df = screen_stocks(symbols)

if not df.empty:
    st.dataframe(df, use_container_width=True)
else:
    st.info("No tickers met the criteria.")
