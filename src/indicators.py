# indicators.py
import pandas as pd
import numpy as np

def calculate_ema(series: pd.Series, span: int) -> pd.Series:
    """Calculate Exponential Moving Average"""
    return series.ewm(span=span, adjust=False).mean()

def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index"""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(0)

def calculate_macd(series: pd.Series, short_span: int = 12, long_span: int = 26, signal_span: int = 9):
    """Calculate MACD and Signal line"""
    ema_short = calculate_ema(series, short_span)
    ema_long = calculate_ema(series, long_span)
    macd = ema_short - ema_long
    signal = macd.ewm(span=signal_span, adjust=False).mean()
    return macd, signal

def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate Average True Range (ATR)"""
    high = df['High']
    low = df['Low']
    close = df['Close']
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return atr.fillna(0)

def calculate_volume_spike(df: pd.DataFrame, avg_period: int = 20) -> pd.Series:
    """Calculate Volume Spike as percentage vs average volume"""
    avg_vol = df['Volume'].rolling(window=avg_period).mean()
    vol_spike = (df['Volume'] - avg_vol) / avg_vol * 100
    return vol_spike.fillna(0)

def calculate_percent_up_days(df: pd.DataFrame, lookback_days: int = 20) -> pd.Series:
    """Calculate percentage of up days over the last lookback_days"""
    up_days = (df['Close'].diff() > 0).rolling(window=lookback_days).sum()
    percent_up = (up_days / lookback_days) * 100
    return percent_up.fillna(0)

def calculate_indicators(df: pd.DataFrame, ema_fast=50, ema_slow=200,
                         rsi_threshold=55, volume_spike_pct=1.5, atr_pct=1.0):
    """
    Calculate all required indicators and return a DataFrame with new columns.
    `df` must contain ['Open', 'High', 'Low', 'Close', 'Volume'].
    """
    df = df.copy()

    # EMA indicators
    df['EMA_Fast'] = calculate_ema(df['Close'], ema_fast)
    df['EMA_Slow'] = calculate_ema(df['Close'], ema_slow)

    # RSI
    df['RSI'] = calculate_rsi(df['Close'])
    
    # MACD and signal line
    df['MACD'], df['MACD_Signal'] = calculate_macd(df['Close'])

    # ATR and ATR% (ATR divided by Close price)
    df['ATR'] = calculate_atr(df)
    df['ATR_Percent'] = (df['ATR'] / df['Close']) * 100

    # Volume spike percentage
    df['VolumeSpike'] = calculate_volume_spike(df)

    # Percent up days over last 20 days
    df['Percent_Up_Days'] = calculate_percent_up_days(df)

    return df

