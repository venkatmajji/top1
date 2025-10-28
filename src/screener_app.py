import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange
from spy_universe import get_spy_tickers

# ------------------------- Config -------------------------
st.set_page_config(page_title="1% Daily Screener", layout="centered")
st.title("📈 1% Daily Screener with Alpaca Data and Manual Trading")

# Alpaca API Keys
ALPACA_KEY = os.getenv("ALPACA_KEY", st.secrets.get("alpaca_key", ""))
ALPACA_SECRET = os.getenv("ALPACA_SECRET", st.secrets.get("alpaca_secret", ""))
client = StockHistoricalDataClient(ALPACA_KEY, ALPACA_SECRET)
trading_client = TradingClient(ALPACA_KEY, ALPACA_SECRET, paper=True)

# ------------------------- Parameters -------------------------
MIN_SCORE = st.sidebar.slider("Minimum Score to Screen", 1, 6, 3)
UP_PCT_DAYS = 0.3
VOLUME_MULT = 1.5
ATR_PCT_THRESHOLD = 0.02

spy_tickers = get_spy_tickers()

# ------------------------- User Input -------------------------
use_spy = st.checkbox("Use all S&P 500 (SPY) tickers")
if use_spy:
    default_val = ",".join(spy_tickers)
else:
    default_val = "AAPL,MSFT,NVDA,AMZN,GOOGL"
symbols_input = st.text_area("Enter comma-separated tickers:", value=default_val)
symbols = [s.strip().upper() for s in symbols_input.split(",") if s.strip()]

def fix_special_tickers(symbols):
    fixed_symbols = []
    for sym in symbols:
        if '-' in sym:
            sym = sym.replace('-', '.')
        fixed_symbols.append(sym)
    return fixed_symbols

symbols = fix_special_tickers(symbols)

# ------------------------- Screener Function -------------------------
def score_stock(symbol):
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=60)
        request_params = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame.Day,
            start=start_date,
            end=end_date,
            feed='iex'
        )
        bars = client.get_stock_bars(request_params)
        df = bars.df
        if df.empty or len(df) < 20:
            raise ValueError("Insufficient data")

        close = df['close']
        volume = df['volume']
        high = df['high']
        low = df['low']

        ema50 = EMAIndicator(close, window=50).ema_indicator()
        ema200 = EMAIndicator(close, window=200).ema_indicator()
        rsi = RSIIndicator(close).rsi()
        macd = MACD(close).macd_diff()
        atr = AverageTrueRange(high, low, close).average_true_range()

        price = float(close.iloc[-1])
        ema50_val = float(ema50.iloc[-1])
        ema200_val = float(ema200.iloc[-1])
        rsi_val = float(rsi.iloc[-1])
        macd_val = float(macd.iloc[-1])
        atr_val = float(atr.iloc[-1])
        atr_pct = atr_val / price

        score = 0
        if price > ema50_val > ema200_val: score += 1
        if rsi_val > 55: score += 1
        if macd_val > 0: score += 1
        if volume.iloc[-1] > volume.rolling(20).mean().iloc[-1] * VOLUME_MULT: score += 1

        daily_returns = close.pct_change()
        up_1_pct_days = (daily_returns > 0.01).sum()
        if up_1_pct_days / len(daily_returns.dropna()) > UP_PCT_DAYS: score += 1

        if atr_pct > ATR_PCT_THRESHOLD: score += 1

        return {
            "Ticker": symbol,
            "Score": score,
            "Price": round(price, 2),
            "Vol×20": f"{volume.iloc[-1] / volume.rolling(20).mean().iloc[-1]:.1f}x",
            "%Up1%(20d)": f"{(up_1_pct_days / len(daily_returns.dropna()) * 100):.0f}%",
            "ATR%": f"{atr_pct * 100:.1f}%"
        }
    except Exception as e:
        st.warning(f"⚠️ {symbol} error: {e}")
        return None

def screen_stocks(symbols):
    results = []
    for sym in symbols:
        res = score_stock(sym)
        if res and res["Score"] >= MIN_SCORE:
            results.append(res)
    return pd.DataFrame(results).sort_values("Score", ascending=False) if results else pd.DataFrame()

# ------------------------- Trading Functions -------------------------
if "trade_log" not in st.session_state:
    st.session_state.trade_log = []

# To hold per-ticker qty in session_state with default 1
for symbol in symbols:
    key = f"qty_{symbol}"
    if key not in st.session_state:
        st.session_state[key] = 1

def place_order(symbol, qty, side):
    try:
        market_order_data = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=side,
            time_in_force=TimeInForce.GTC
        )
        trading_client.submit_order(market_order_data)
        st.success(f"{side.capitalize()} order placed: {qty} shares of {symbol}")
        st.session_state.trade_log.append({
            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Ticker": symbol,
            "Side": side,
            "Quantity": qty
        })
    except Exception as e:
        st.error(f"Failed to place order for {symbol}: {e}")

# ------------------------- Display and Manual Trading -------------------------
df = screen_stocks(symbols)
if df.empty:
    st.error("No tickers met the criteria.")
else:
    st.write("### Screener Results")

    for idx, row in df.iterrows():
        ticker = row['Ticker']
        price = row['Price']
        score = row['Score']

        col_ticker, col_qty, col_value, col_buy, col_sell = st.columns([3, 1, 2, 1, 1])

        col_ticker.write(f"{ticker} (Score: {score}), Price: ${price}")

        qty_key = f"qty_{ticker}"
        qty = col_qty.number_input(
            label="", min_value=1, value=st.session_state[qty_key], key=qty_key
        )
        st.session_state[qty_key] = qty  # update session value

        total_value = round(qty * price, 2)
        col_value.write(f"Value: ${total_value}")

        if col_buy.button(f"Buy", key=f"buy_{ticker}"):
            place_order(ticker, qty, OrderSide.BUY)
        if col_sell.button(f"Sell", key=f"sell_{ticker}"):
            place_order(ticker, qty, OrderSide.SELL)

    st.write("### Trade Log")
    if st.session_state.trade_log:
        st.table(st.session_state.trade_log)
    else:
        st.write("No trades placed yet.")
