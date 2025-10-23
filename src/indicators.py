# indicators.py

# Adjusted lookback windows and thresholds
EMA_FAST_WINDOW = 20       # Reduced from 50 for shorter history
EMA_SLOW_WINDOW = 50       # Reduced from 200 for shorter history
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
ATR_PERIOD = 14
MIN_BARS_REQUIRED = 20     # Lowered minimum bars requirement

# Thresholds for scoring
RSI_MIN_THRESHOLD = 55
VOLUME_SPIKE_MULTIPLIER = 1.5
ATR_PERCENT_THRESHOLD = 0.02
UP_PERCENT_DAYS_THRESHOLD = 0.3

# Functions for indicators using ta library

from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange

def calculate_ema_fast(close):
    return EMAIndicator(close, window=EMA_FAST_WINDOW).ema_indicator()

def calculate_ema_slow(close):
    return EMAIndicator(close, window=EMA_SLOW_WINDOW).ema_indicator()

def calculate_rsi(close):
    return RSIIndicator(close, window=RSI_PERIOD).rsi()

def calculate_macd_diff(close):
    macd = MACD(close, window_slow=MACD_SLOW, window_fast=MACD_FAST, window_sign=MACD_SIGNAL)
    return macd.macd_diff()

def calculate_atr(high, low, close):
    return AverageTrueRange(high, low, close, window=ATR_PERIOD).average_true_range()

def sufficient_data_check(df):
    return len(df) >= MIN_BARS_REQUIRED

# Scoring thresholds and utility params can be included here and imported in screener_app.py
