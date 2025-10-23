# alpaca.py
import os
from alpaca_trade_api.rest import REST, TimeFrame

class AlpacaAPI:
    def __init__(self):
        self.API_KEY = os.getenv("ALPACA_KEY")
        self.API_SECRET = os.getenv("ALPACA_SECRET")
        self.BASE_URL = os.getenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets")
        self.api = REST(self.API_KEY, self.API_SECRET, self.BASE_URL, api_version="v2")

    def get_account(self):
        return self.api.get_account()

    def submit_order(self, symbol, qty, side, type="market", time_in_force="day"):
        """Submit a trade order."""
        try:
            order = self.api.submit_order(
                symbol=symbol,
                qty=qty,
                side=side,
                type=type,
                time_in_force=time_in_force
            )
            return order
        except Exception as e:
            print(f"Order submission failed: {e}")
            return None

    def submit_trades(self, df):
        """Submit trades for screened stocks - placeholder logic."""
        for _, row in df.iterrows():
            symbol = row['Symbol']
            qty = 1  # Placeholder position size
            side = "buy"  # Example: buy signals only
            order = self.submit_order(symbol, qty, side)
            if order:
                print(f"Order submitted for {symbol}, id={order.id}")

    def get_last_quote(self, symbol):
        """Get latest quote for the symbol."""
        try:
            quote = self.api.get_latest_quote(symbol)
            return quote
        except Exception as e:
            print(f"Failed to fetch quote for {symbol}: {e}")
            return None

    def get_bars(self, symbol, timeframe=TimeFrame.Minute, limit=100):
        """Get historical bars for symbol."""
        try:
            bars = self.api.get_bars(symbol, timeframe, limit=limit).df
            return bars
        except Exception as e:
            print(f"Failed to get bars for {symbol}: {e}")
            return None


# Usage example:
# alpaca = AlpacaAPI()
# account = alpaca.get_account()
# print(account)
