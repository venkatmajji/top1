import os
import streamlit as st
import pandas as pd
import yfinance as yf
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator

# -------------- Alpaca setup (optional, not required to run base screener) --------------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))

# -------------- Indicator helpers --------------
def ema(series, window):
    return EMAIndicator(close=series, window=window).ema_indicator()

def rsi(series, window=14):
    return RSIIndicator(close=series, window=window).rsi()

def macd(series):
    return MACD(close=series).macd_diff()

# -------------- Screener logic --------------
def screen_stocks(symbols):
    results = []

    for symbol in symbols:
        try:
            df = yf.download(symbol, period="60d", interval="1d", progress=False)
            if df.empty or "Close" not in df.columns:
                st.warning(f"{symbol} has no data")
                continue

            close_s = df["Close"].dropna()

            # Convert to float using iloc[0] to avoid FutureWarnings
            price      = float(close_s.iloc[-1])
            ema50_val  = float(ema(close_s, 50).iloc[-1])
            ema200_val = float(ema(close_s, 200).iloc[-1])
            rsi_val    = float(rsi(close_s).iloc[-1])
            macd_val   = float(macd(close_s).iloc[-1])

            score = 0
            if price > ema50_val > ema200_val:
                score += 1
            if rsi_val > 55:
                score += 1
            if macd_val > 0:
                score += 1
            # Add more criteria if needed

            results.append({
                "Ticker": symbol,
                "Price": f"{price:.2f}",
                "EMA50": f"{ema50_val:.2f}",
                "EMA200": f"{ema200_val:.2f}",
                "RSI": f"{rsi_val:.1f}",
                "MACD": f"{macd_val:.2f}",
                "Score": score
            })

        except Exception as e:
            st.warning(f"\u26a0\ufe0f {symbol} error: {e}")
            continue

    if not results:
        st.warning("No valid data returned.")
        return pd.DataFrame()

    return pd.DataFrame(results).sort_values("Score", ascending=False)

# -------------- Streamlit UI --------------
st.set_page_config(page_title="1% Screener", layout="centered")
st.title("\ud83d\udcca 1% Daily Screener")

symbols = st.text_area("Enter comma-separated tickers:",
                       value="AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,AMD,CRM,ADBE")
symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]

if st.button("Run Screener"):
    with st.spinner("Analyzing tickers..."):
        df = screen_stocks(symbol_list)
        if not df.empty:
            st.dataframe(df, use_container_width=True)
        else:
            st.warning("No tickers met the criteria.")
