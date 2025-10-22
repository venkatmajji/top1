import os
import pandas as pd
import streamlit as st
import yfinance as yf
from datetime import datetime, timezone, timedelta
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockQuotesRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

# -------------------------------------
# ✅ Constants & Configs
# -------------------------------------
DEFAULT_TICKERS = "AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AMD, CRM, ADBE"
DEFAULT_MIN_SCORE = 3
ATR_PCT_THRESHOLD = 0.02
VOLUME_MULT = 1.5
UP_PCT_DAYS = 0.3

# -------------------------------------
# ✅ Alpaca Setup
# -------------------------------------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or secrets.toml")
    st.stop()

hist_client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# -------------------------------------
# ✅ Helpers
# -------------------------------------
def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame(slice_minutes, TimeFrameUnit.Minute),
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

def get_spread_pct(symbol: str) -> float:
    quote = hist_client.get_stock_latest_quote(symbol)
    bid = quote.bid_price
    ask = quote.ask_price
    if bid and ask:
        mid = (bid + ask) / 2
        return float((ask - bid) / mid)
    return 9.99

def spy_recent_return(minutes: int = 30) -> float:
    bars = yf.download("SPY", period="1d", interval="5m", progress=False)
    if len(bars) < minutes // 5 + 1:
        return 0.0
    recent = bars["Close"].pct_change().tail(minutes // 5)
    return float((recent + 1).prod() - 1)

# -------------------------------------
# ✅ Core Screener Logic
# -------------------------------------
def ema(series, window):
    return EMAIndicator(close=series, window=window).ema_indicator()

def rsi(series):
    return RSIIndicator(close=series).rsi()

def macd_cross(series):
    macd = MACD(close=series)
    return macd.macd_diff()

def screen_stocks(tickers):
    results = []
    for ticker in tickers:
        try:
            df = yf.download(ticker, period="3mo", interval="1d", progress=False)
            if df.empty or len(df) < 50:
                st.warning(f"⚠️ {ticker}: insufficient data returned")
                continue

            close_s = df["Close"].dropna()
            price = float(close_s.iloc[-1])
            ema50_val = float(ema(close_s, 50).iloc[-1])
            ema200_val = float(ema(close_s, 200).iloc[-1])
            rsi_val = float(rsi(close_s).iloc[-1])
            macd_val = macd_cross(close_s).iloc[-1]

            vol_ratio = get_intraday_vol_ratio(ticker)
            spread_pct = get_spread_pct(ticker)

            # Calculate % of past 20 days where stock closed up >1%
            up_pct = (df["Close"].pct_change().dropna().tail(20) > 0.01).mean()
            atr = df["High"].tail(20) - df["Low"].tail(20)
            atr_pct = float((atr / df["Close"].tail(20)).mean())

            score = 0
            if price > ema50_val > ema200_val:
                score += 1
            if rsi_val > 55:
                score += 1
            if macd_val > 0:
                score += 1
            if vol_ratio > VOLUME_MULT:
                score += 1
            if up_pct > UP_PCT_DAYS:
                score += 1
            if atr_pct > ATR_PCT_THRESHOLD:
                score += 1

            results.append({
                "Ticker": ticker,
                "Score": score,
                "Price": round(price, 2),
                "Vol×20": f"{vol_ratio:.1f}x",
                "%Up1%(20d)": f"{up_pct*100:.0f}%",
                "ATR%": f"{atr_pct*100:.1f}%",
                "Spread%": f"{spread_pct*100:.2f}%"
            })
        except Exception as e:
            st.warning(f"⚠️ {ticker} error: {e}")

    return pd.DataFrame(results).sort_values("Score", ascending=False)

# -------------------------------------
# ✅ Streamlit UI
# -------------------------------------
st.set_page_config(page_title="1% Screener", layout="wide")
st.title("📈 1% Intraday Screener")

st.sidebar.header("📊 Screener Settings")
user_tickers = st.sidebar.text_area("Tickers (comma-separated)", value=DEFAULT_TICKERS)
tickers = [t.strip().upper() for t in user_tickers.split(",") if t.strip()]
min_score = st.sidebar.slider("Minimum Score", 0, 6, DEFAULT_MIN_SCORE)

if st.sidebar.button("Run Screener"):
    st.write(f"### ▶️ Current thresholds")
    st.write(f"• ATR% ≥ {ATR_PCT_THRESHOLD*100:.2f}%  • Volume > {VOLUME_MULT}x avg  • %Up1%(20d) > {UP_PCT_DAYS*100:.0f}%")
    with st.spinner("Screening …"):
        results_df = screen_stocks(tickers)
    if results_df.empty:
        st.warning("No data returned; check symbols/API.")
    else:
        st.dataframe(results_df[results_df.Score >= min_score], use_container_width=True)
        st.caption(f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
