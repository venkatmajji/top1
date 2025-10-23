import os
import streamlit as st
import yfinance as yf
import pandas as pd
from datetime import datetime
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator, MACD

# -------------- Streamlit UI Setup --------------
st.set_page_config(page_title="1% Screener", layout="centered")
st.title("📈 1% Daily Screener")

symbols = st.text_area("Enter comma-separated tickers:",
                       value="AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,AMD,CRM,ADBE")
symbols = [s.strip().upper() for s in symbols.split(",") if s.strip()]

# -------------- Helper Functions --------------
def download_data(symbol, days=30):
    try:
        df = yf.download(symbol, period=f"{days}d", interval="1d", progress=False)
        if df.empty or "Close" not in df:
            raise ValueError("No data returned")
        return df
    except Exception as e:
        st.warning(f"⚠️ {symbol} error: {e}")
        return None

def calculate_score(data):
    close = data["Close"]

    rsi_val = RSIIndicator(close).rsi().iloc[-1]
    ema50_val = EMAIndicator(close, window=50).ema_indicator().iloc[-1]
    ema200_val = EMAIndicator(close, window=200).ema_indicator().iloc[-1]
    macd_diff = MACD(close).macd_diff().iloc[-1]

    score = 0
    if close.iloc[-1] > ema50_val > ema200_val:
        score += 1
    if rsi_val > 55:
        score += 1
    if macd_diff > 0:
        score += 1

    # Volume > 20-day average
    vol_today = data["Volume"].iloc[-1]
    vol_avg = data["Volume"].rolling(20).mean().iloc[-1]
    if vol_today > vol_avg:
        score += 1

    # % Up Days over 1%
    pct_change = data["Close"].pct_change()
    pct_up_days = (pct_change > 0.01).sum() / len(pct_change)
    if pct_up_days > 0.3:
        score += 1

    # ATR %
    atr = (data["High"] - data["Low"]).rolling(14).mean().iloc[-1]
    atr_pct = atr / close.iloc[-1]
    if atr_pct > 0.015:
        score += 1

    return {
        "Score": score,
        "Price": close.iloc[-1],
        "Vol×20": f"{vol_today / vol_avg:.1f}x",
        "%Up1%(20d)": f"{pct_up_days * 100:.0f}%",
        "ATR%": f"{atr_pct * 100:.1f}%"
    }

# -------------- Screener Engine --------------
def screen_stocks(symbols):
    results = []
    for sym in symbols:
        data = download_data(sym)
        if data is not None:
            try:
                metrics = calculate_score(data)
                results.append({"Ticker": sym, **metrics})
            except Exception as e:
                st.warning(f"⚠️ {sym} error: {e}")
    if not results:
        st.error("No valid data returned.")
        return pd.DataFrame()
    return pd.DataFrame(results).sort_values("Score", ascending=False)

# -------------- Display Results --------------
if st.button("Run Screener"):
    df = screen_stocks(symbols)
    if not df.empty:
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No tickers met the criteria.")
