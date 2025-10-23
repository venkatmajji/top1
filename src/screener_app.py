import streamlit as st
import pandas as pd
import logging
import datetime
from indicators import calculate_indicators  # Should be implemented separately
from alpaca_local import AlpacaAPI  # Placeholder for Alpaca integration

# Setup logging for diagnostics and live analysis
logging.basicConfig(filename="screener_logs.log", level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

st.set_page_config(page_title="1Percent Stock Screener", layout="wide")

@st.cache_data(ttl=600)
def load_market_data():
    """
    Load market data, cached for 10 minutes to improve performance.
    Ideally replace with async fetch from API or database.
    """
    # Placeholder for your data source
    df = pd.read_csv("data/market_data.csv") 
    return df

def score_row(row, rsi_threshold, macd_signal_filter, volume_spike_threshold, atr_percent_threshold):
    """
    Apply scoring logic per row based on passed parameters.
    Returns score out of 6.
    """
    score = 0
    score += 1 if row["EMA_Fast"] > row["EMA_Slow"] else 0
    score += 1 if row["RSI"] > rsi_threshold else 0

    if macd_signal_filter:
        score += 1 if row["MACD"] > row["MACD_Signal"] else 0
    else:
        score += 1  # Count as passed if MACD filter disabled

    score += 1 if row["VolumeSpike"] > volume_spike_threshold else 0
    score += 1 if row["ATR_Percent"] > atr_percent_threshold else 0
    score += 1 if row["Percent_Up_Days"] > 50 else 0
    return score

def main():
    st.title("1Percent Intraday Stock Screener")

    # Load market data (consider replacement with live API)
    df = load_market_data()

    # Sidebar parameters for dynamic threshold tuning
    st.sidebar.header("Filters and Parameters")
    ema_fast = st.sidebar.slider("Fast EMA Length", 10, 100, 50, step=1)
    ema_slow = st.sidebar.slider("Slow EMA Length", 50, 300, 200, step=1)
    rsi_threshold = st.sidebar.slider("RSI Min Threshold", 0, 100, 55, step=1)
    macd_signal_filter = st.sidebar.checkbox("Enable MACD > Signal Filter", value=True)
    volume_spike_threshold = st.sidebar.slider("Volume Spike %", 0.0, 5.0, 1.5, step=0.1)
    atr_percent_threshold = st.sidebar.slider("ATR % Threshold", 0.0, 5.0, 1.0, step=0.1)
    min_score = st.sidebar.slider("Minimum Score to Screen", 0, 6, 3, step=1)

    # Calculate technical indicators modularly
    indicators_df = calculate_indicators(
        df,
        ema_fast=ema_fast,
        ema_slow=ema_slow,
        rsi_threshold=rsi_threshold,
        volume_spike_pct=volume_spike_threshold,
        atr_pct=atr_percent_threshold,
    )

    # Calculate scores using scoring function
    indicators_df["Score"] = indicators_df.apply(
        lambda row: score_row(
            row,
            rsi_threshold,
            macd_signal_filter,
            volume_spike_threshold,
            atr_percent_threshold,
        ),
        axis=1,
    )

    # Filter stocks meeting minimum score
    screened_df = indicators_df[indicators_df["Score"] >= min_score].copy()
    st.write(f"Screened {len(screened_df)} stocks with score >= {min_score}")

    # Show filtered stocks
    st.dataframe(screened_df, height=600)

    # Log the screening event and parameters
    logging.info(
        f"Screened {len(screened_df)} stocks at {datetime.datetime.now()} with params: "
        f"EMA({ema_fast},{ema_slow}), RSI>{rsi_threshold}, MACD filter={macd_signal_filter}, "
        f"Volume spike>{volume_spike_threshold}%, ATR>{atr_percent_threshold}%"
    )

    # Simulated trade send button placeholder
    if st.button("Send Trades to Alpaca (Demo)"):
        AlpacaAPI.submit_trades(screened_df)
        st.success("Trade order submission simulated.")

if __name__ == "__main__":
    main()
