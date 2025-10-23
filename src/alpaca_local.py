# alpaca_local.py
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

import os

class AlpacaAPI:
    def __init__(self):
        # Use your environment variables or any settings config
        self.API_KEY = os.getenv("ALPACA_KEY")
        self.API_SECRET = os.getenv("ALPACA_SECRET")
        self.trading_client = TradingClient(self.API_KEY, self.API_SECRET, paper=True)

    def submit_order(self, symbol, qty, side="buy"):
        market_order_data = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
        )
        order = self.trading_client.submit_order(order_data=market_order_data)
        return order

    def submit_trades(self, df):
        for _, row in df.iterrows():
            symbol = row['Symbol']
            qty = 1  # placeholder
            self.submit_order(symbol, qty, side="buy")
