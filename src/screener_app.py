import os
import pandas as pd
import streamlit as st
import yfinance as yf
from datetime import datetime, timezone, timedelta
from ta.momentum import RSIIndicator
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockQuotesRequest
from alpaca.data.timeframe import TimeFrame

# ----------------- Alpaca Credentials -----------------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or secrets.toml")
    st.stop()

client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# ----------------- Screener Parameters -----------------
ATR_PCT_THRESHOLD = float(os.getenv("ATR_PCT_THRESHOLD", st.secrets.get("atr_pct_threshold", 0.02)))
VOLUME_MULT = float(os.getenv("VOLUME_MULT", st.secrets.get("volume_mult", 1.5)))
UP_PCT_DAYS = float(os.getenv("UP_PCT_DAYS", st.secrets.get("up_pct_days", 0.3)))
DEFAULT_MIN_SCORE = int(os.getenv("DEFAULT_MIN_SCORE", st.secrets.get("default_min_score", 3)))

# ----------------- Helper Functions -----------------
def ema(series, window):
    return series.ewm(span=window).mean()

def rsi(series):
    return RSIIndicator(close=series).rsi()

def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=start,
        end=now,
    )
    bars = client.get_stock_bars(req).df
    if bars.empty or symbol not in bars.index.get_level_values(0):
        return 0.0
    df = bars.loc[symbol]
    df.index = df.index.tz_convert("UTC")
    recent_time = df.index.max()
    latest_vol = df.loc[recent_time, "volume"]
    avg_vol = df.groupby(df.index.time)["volume"].mean().get(recent_time.time(), 0)
    return float(latest_vol / avg_vol) if avg_vol else 0.0

def get_spread_pct(symbol: str) -> float:
    try:
        quote = client.get_stock_latest_quote(symbol).quote
        if quote and quote.bid_price and quote.ask_price:
            mid = (quote.ask_price + quote.bid_price) / 2
            return float((quote.ask_price - quote.bid_price) / mid)
        return 9.99
    except:
        return 9.99

def screen_stocks(tickers):
    results = []
    for ticker in tickers:
        try:
            df = yf.download(ticker, period="6mo", interval="1d", progress=False)
            if df.empty or len(df) < 50:
                st.warning(f"⚠️ {ticker}: insufficient data")
                continue

            close_s = df["Close"].dropna().squeeze()

            price = float(close_s.iloc[-1])
            ema50_val = float(ema(close_s, 50).iloc[-1])
            ema200_val = float(ema(close_s, 200).iloc[-1])
            rsi_val = float(rsi(close_s).iloc[-1])

            trend_score = int(price > ema50_val > ema200_val)
            rsi_score = int(rsi_val > 55)

            macd = close_s.ewm(span=12).mean() - close_s.ewm(span=26).mean()
            signal = macd.ewm(span=9).mean()
            macd_score = int(macd.iloc[-1] > signal.iloc[-1])

            volume_avg = df["Volume"].rolling(window=20).mean()
            vol_score = int(df["Volume"].iloc[-1] > volume_avg.iloc[-1] * VOLUME_MULT)

            pct_up_days = (df["Close"].pct_change() > 0.01).tail(20).mean()
            up_score = int(pct_up_days > UP_PCT_DAYS)

            atr = (df["High"] - df["Low"]).rolling(14).mean()
            atr_pct = (atr / df["Close"]).iloc[-1]
            atr_score = int(atr_pct > ATR_PCT_THRESHOLD)

            score = sum([trend_score, rsi_score, macd_score, vol_score, up_score, atr_score])

            results.append({
                "Ticker": ticker,
                "Score": score,
                "Price": f"${price:.2f}",
                "Vol×20": f"{vol_score} ({df['Volume'].iloc[-1] / volume_avg.iloc[-1]:.1f}x)",
                "%Up1%(20d)": f"{pct_up_days:.0%}",
                "ATR%": f"{atr_pct:.2%}",
            })

        except Exception as e:
            st.warning(f"⚠️ {ticker} error: {e}")
            continue
    return results

# ----------------- Streamlit App -----------------
st.set_page_config(page_title="1% Screener", layout="wide")
st.title("📈 1% Intraday Momentum Screener")

st.markdown("""
A smart scanner that looks for high-probability stocks likely to move +1% intraday, based on momentum, volume, volatility, and trend strength.
""")

user_tickers = st.sidebar.text_area("Tickers (comma-separated)", value="AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AMD, CRM, ADBE")
symbols = [t.strip().upper() for t in user_tickers.split(",") if t.strip()]

min_score = st.sidebar.slider("Minimum Score", 0, 6, DEFAULT_MIN_SCORE)

if st.sidebar.button("Run Screener"):
    with st.spinner("🔍 Screening in progress..."):
        results = screen_stocks(symbols)
        if not results:
            st.warning("No data returned or all stocks failed filter. Try adjusting thresholds.")
        else:
            df = pd.DataFrame(results)
            if "Score" not in df.columns:
                st.warning("⚠️ 'Score' column missing from results.")
                st.write(df)
                st.stop()

            df = df[df["Score"] >= min_score].sort_values("Score", ascending=False)
            st.dataframe(df, use_container_width=True)
