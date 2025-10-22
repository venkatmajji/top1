import os
import pandas as pd
import streamlit as st
import yfinance as yf
from datetime import datetime, timezone, timedelta
from alpaca.data.historical import StockHistoricalDataClient, StockBarsRequest, StockQuoteRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

# -----------------------
# ✅ SETUP + TITLE
# -----------------------
st.set_page_config(page_title="1Percent Screener", layout="wide")
st.title("📈 1Percent Stock Screener")
st.write("Debug: App started running.")

# -----------------------
# ✅ API Keys
# -----------------------
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("❌ Alpaca keys missing. Set in .env or .streamlit/secrets.toml")
    st.stop()

hist_client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# -----------------------
# ✅ Helpers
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
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame(slice_minutes, TimeFrameUnit.Minute),
        start=start,
        end=now
    )
    bars = hist_client.get_stock_bars(req).df
    if bars.empty: return 0.0
    latest_ts = bars.index.max()
    latest_vol = bars.loc[latest_ts, "volume"]
    mean_vol = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
    return float(latest_vol / mean_vol) if mean_vol else 0.0

def get_spread_pct(symbol: str) -> float:
    quote = hist_client.get_stock_latest_quote(symbol)
    if quote.bid_price and quote.ask_price:
        mid = (quote.bid_price + quote.ask_price) / 2
        return float((quote.ask_price - quote.bid_price) / mid)
    return 9.99

# -----------------------
# ✅ Screener Logic
# -----------------------

DEFAULT_TICKERS = "AAPL,MSFT,AMZN,NVDA,GOOGL,META,TSLA,AMD,CRM,ADBE"
ATR_PCT_THRESHOLD = float(st.secrets.get("ATR_PCT_THRESHOLD", 0.015))
VOLUME_MULT = float(st.secrets.get("VOLUME_MULT", 1.5))
UP_PCT_DAYS = float(st.secrets.get("UP_PCT_DAYS", 0.3))
DEFAULT_MIN_SCORE = int(st.secrets.get("DEFAULT_MIN_SCORE", 3))

def screen_stocks(tickers):
    top_rows = []
    for ticker in tickers:
        try:
            df = yf.download(ticker, period="6mo", interval="1d", progress=False)
            if df.empty or len(df) < 50:
                st.warning(f"⚠️ {ticker}: insufficient data.")
                continue

            close_series = df["Close"].dropna()
            close = float(close_series.iat[-1])
            ema50 = float(ema(close_series, 50).iat[-1])
            ema200 = float(ema(close_series, 200).iat[-1])
            rsi_val = float(rsi(close_series).iat[-1])
            macd = ema(close_series, 12) - ema(close_series, 26)
            macd_cross = macd.diff().iat[-1] > 0

            pct_up = (df["Close"].pct_change() > 0.01).rolling(20).mean().iat[-1]
            atr = df["High"] - df["Low"]
            atr_pct = atr.rolling(14).mean().iat[-1] / close

            vol_ratio = get_intraday_vol_ratio(ticker)
            spread_pct = get_spread_pct(ticker)

            score = sum([
                close > ema50 > ema200,
                rsi_val > 55,
                macd_cross,
                vol_ratio > VOLUME_MULT,
                pct_up > UP_PCT_DAYS,
                atr_pct > ATR_PCT_THRESHOLD
            ])

            row = {
                "Ticker": ticker,
                "Price": round(close, 2),
                "Score": score,
                "RSI": int(rsi_val),
                "Vol×20": round(vol_ratio, 2),
                "%Up1%(20d)": f"{int(pct_up * 100)}%",
                "ATR%": f"{atr_pct * 100:.2f}%"
            }

            top_rows.append(row)
        except Exception as e:
            st.warning(f"❌ {ticker} error: {e}")
            continue

    return pd.DataFrame(top_rows)

# -----------------------
# ✅ UI
# -----------------------

st.sidebar.header("⚙️ Settings")
user_tickers = st.sidebar.text_area("Tickers (comma-separated)", DEFAULT_TICKERS)
tickers = [t.strip().upper() for t in user_tickers.split(",") if t.strip()]
min_score = st.sidebar.slider("Minimum Score", 0, 6, DEFAULT_MIN_SCORE)

if st.sidebar.button("▶️ Run Screener"):
    st.write(f"• ATR% ≥ {ATR_PCT_THRESHOLD*100:.2f}%  • Vol > {VOLUME_MULT}× avg  • UpDays > {int(UP_PCT_DAYS*100)}%")
    with st.spinner("Running screener..."):
        df = screen_stocks(tickers)

    if df.empty:
        st.warning("⚠️ No qualifying stocks found.")
    else:
        top_df = df[df["Score"] >= min_score].sort_values("Score", ascending=False)
        st.subheader(f"Top Candidates (Score ≥ {min_score})")
        st.dataframe(top_df, use_container_width=True)

st.success("✅ End of script reached.")
