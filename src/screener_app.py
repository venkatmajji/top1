import os
import pandas as pd
import streamlit as st
import yfinance as yf
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange
from datetime import datetime, timezone, timedelta
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestQuoteRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

# -------------------- Config --------------------
ATR_PCT_THRESHOLD = float(os.getenv("ATR_PCT_THRESHOLD", st.secrets.get("ATR_PCT_THRESHOLD", 0.02)))
VOLUME_MULT = float(os.getenv("VOLUME_MULT", st.secrets.get("VOLUME_MULT", 1.5)))
UP_PCT_DAYS = float(os.getenv("UP_PCT_DAYS", st.secrets.get("UP_PCT_DAYS", 0.3)))
DEFAULT_MIN_SCORE = int(os.getenv("DEFAULT_MIN_SCORE", st.secrets.get("DEFAULT_MIN_SCORE", 3)))

ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key"))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret"))
BASE_URL = os.getenv("APCA_API_BASE_URL", st.secrets.get("APCA_API_BASE_URL", "https://paper-api.alpaca.markets/v2"))

if not ALPACA_KEY or not ALPACA_SECRET:
    st.error("Alpaca API keys missing – add to environment or secrets.toml")
    st.stop()

client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)

# -------------------- Indicators --------------------
def get_indicators(df):
    close = df['Close']
    high = df['High']
    low = df['Low']

    ema50 = EMAIndicator(close=close, window=50).ema_indicator().squeeze()
    ema200 = EMAIndicator(close=close, window=200).ema_indicator().squeeze()
    rsi = RSIIndicator(close=close).rsi().squeeze()
    atr = AverageTrueRange(high=high, low=low, close=close).average_true_range().squeeze()

    return ema50, ema200, rsi, atr

# -------------------- Alpaca Helpers --------------------
def get_intraday_vol_ratio(symbol: str, window_days: int = 30, slice_minutes: int = 15) -> float:
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame(slice_minutes, TimeFrameUnit.Minute),
        start=start,
        end=now,
    )
    bars = client.get_stock_bars(req).df
    if bars.empty:
        return 0.0

    latest_ts = bars.index.max()
    latest_vol = bars.loc[latest_ts, "volume"]
    mean_vol = bars.groupby(bars.index.time)["volume"].mean().loc[latest_ts.time()]
    return float(latest_vol / mean_vol) if mean_vol else 0.0

def get_spread_pct(symbol: str) -> float:
    try:
        quote = client.get_stock_latest_quote(StockLatestQuoteRequest(symbol_or_symbols=symbol))
        q = quote[symbol]
        if q.bid_price and q.ask_price:
            mid = (q.bid_price + q.ask_price) / 2
            return float((q.ask_price - q.bid_price) / mid)
    except:
        pass
    return 9.99  # fallback if quote fails

# -------------------- Screen Stocks --------------------
def screen_stocks(symbols):
    results = []
    for symbol in symbols:
        try:
            df = yf.download(symbol, period="6mo", progress=False)
            if df.empty or len(df) < 50:
                continue

            ema50, ema200, rsi, atr = get_indicators(df)
            close = df['Close'].iloc[-1]
            price = float(close)
            ema50_val = float(ema50.iloc[-1])
            ema200_val = float(ema200.iloc[-1])
            rsi_val = float(rsi.iloc[-1])
            atr_val = float(atr.iloc[-1])

            # Criteria
            score = 0
            if price > ema50_val > ema200_val:
                score += 1
            if rsi_val > 55:
                score += 1

            macd_cross = df['Close'].ewm(span=12).mean() - df['Close'].ewm(span=26).mean()
            macd_signal = macd_cross.ewm(span=9).mean()
            if macd_cross.iloc[-2] < macd_signal.iloc[-2] and macd_cross.iloc[-1] > macd_signal.iloc[-1]:
                score += 1

            vol_ratio = get_intraday_vol_ratio(symbol)
            if vol_ratio > VOLUME_MULT:
                score += 1

            pct_up = (df['Close'].pct_change() > 0.01).tail(20).mean()
            if pct_up > UP_PCT_DAYS:
                score += 1

            atr_pct = atr_val / price
            if atr_pct > ATR_PCT_THRESHOLD:
                score += 1

            results.append({
                "Ticker": symbol,
                "Score": score,
                "Price": f"{price:.2f}",
                "Vol×20": f"{vol_ratio:.1f}x",
                "%Up1%(20d)": f"{pct_up*100:.0f}%",
                "ATR%": f"{atr_pct*100:.1f}%",
            })
        except Exception as e:
            st.warning(f"⚠️ {symbol} error: {e}")
    return pd.DataFrame(results).sort_values("Score", ascending=False)

# -------------------- Streamlit UI --------------------
st.set_page_config(page_title="1% Screener", layout="centered")
st.title("📈 1% Upside Screener")

symbols = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "CRM", "ADBE"]
st.write(f"Scanning top stocks with thresholds: ATR ≥ {ATR_PCT_THRESHOLD}, Vol > {VOLUME_MULT}x, Up% ≥ {UP_PCT_DAYS*100:.0f}%")

with st.spinner("🔍 Screening stocks..."):
    df = screen_stocks(symbols)

if df.empty:
    st.error("No stocks passed the screen.")
else:
    st.dataframe(df, use_container_width=True)
