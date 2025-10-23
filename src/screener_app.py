# screener_app.py
import streamlit as st
import pandas as pd
import asyncio
from indicators import calculate_indicators  # Assume modularized indicators
from alpaca import AlpacaAPI  # Placeholder for Alpaca integration
import logging
import datetime

# Setup logging
logging.basicConfig(filename='screener_logs.log', level=logging.INFO, 
                    format="%(asctime)s - %(levelname)s - %(message)s")

st.set_page_config(page_title="1Percent Stock Screener", layout='wide')

@st.cache_data(ttl=600)
def load_market_data():
    # Async fetch could be integrated here if supporting it
    # For now, load cached CSV or API data synchronously
    df = pd.read_csv('data/market_data.csv')  # Placeholder path
    return df

def main():
    st.title("1Percent Intraday Stock Screener")
    df = load_market_data()

    # Sidebar: User configurable parameters for dynamic thresholds
    st.sidebar.header("Filters and Parameters")
    ema_fast = st.sidebar.slider("Fast EMA Length", min_value=10, max_value=100, value=50)
    ema_slow = st.sidebar.slider("Slow EMA Length", min_value=50, max_value=300, value=200)
    rsi_threshold = st.sidebar.slider("RSI Min Threshold", min_value=0, max_value=100, value=55)
    macd_signal_filter = st.sidebar.checkbox("MACD > Signal?", value=True)
    volume_spike_threshold = st.sidebar.slider("Volume Spike %", min_value=0.0, max_value=5.0, value=1.5)
    atr_percent_threshold = st.sidebar.slider("ATR % Threshold", min_value=0.0, max_value=5.0, value=1.0)
    min_score = st.sidebar.slider("Minimum Score to Screen", min_value=0, max_value=6, value=3)

    # Calculate indicators modularly with parameters
    indicators_df = calculate_indicators(
        df, 
        ema_fast=ema_fast, 
        ema_slow=ema_slow, 
        rsi_threshold=rsi_threshold,
        volume_spike_pct=volume_spike_threshold,
        atr_pct=atr_percent_threshold
    )

    # Scoring logic - returns a score out of 6 based on filter matches
    def score_row(row):
        score = 0
        score += 1 if row['EMA_Fast'] > row['EMA_Slow'] else 0
        score += 1 if row['RSI'] > rsi_threshold else 0
        score += 1 if (row['MACD'] > row['MACD_Signal']) if macd_signal_filter else True else 0
        score += 1 if row['VolumeSpike'] > volume_spike_threshold else 0
        score += 1 if row['ATR_Percent'] > atr_percent_threshold else 0
        score += 1 if row['Percent_Up_Days'] > 50 else 0
        return score

    indicators_df['Score'] = indicators_df.apply(score_row, axis=1)

    # Filter by minimum score
    screened_df = indicators_df[indicators_df['Score'] >= min_score].copy()
    st.write(f"Screened {len(screened_df)} stocks with score >= {min_score}")

    # Display the screened results
    st.dataframe(screened_df, height=600)

    # Log screening event
    logging.info(f"Screened {len(screened_df)} stocks at {datetime.datetime.now()} with params: "
                 f"EMA({ema_fast},{ema_slow}), RSI>{rsi_threshold}, MACD filter={macd_signal_filter}, "
                 f"Volume spike>{volume_spike_threshold}%, ATR>{atr_percent_threshold}%")

    # Placeholders for Alpaca trading signals
    if st.button("Send Trades to Alpaca (Demo)"):
        AlpacaAPI.submit_trades(screened_df)
        st.success("Trade orders submitted successfully (simulated)")

if __name__ == "__main__":
    main()
