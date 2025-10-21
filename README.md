
# 📈 1Percent Stock Screener

A smart intraday momentum screener that identifies high-probability stocks likely to move **+1% or more in a day**.  
Designed for disciplined retail traders who want a data-backed edge.

---

## 🚀 What It Does

- Analyzes a basket of stocks using technical indicators
- Scores each stock from 0 to 6 based on:
  - ✅ Trend strength (Price > EMA50 > EMA200)
  - ✅ RSI > 55
  - ✅ MACD crossover
  - ✅ Volume > 20-day average
  - ✅ % of Up Days > 1% (last 20 days)
  - ✅ ATR% (volatility filter)
- Displays **top 5 stocks** with score ≥ threshold (default: 3)
- Integrates optional Alpaca API for real-time **bid/ask** + **intraday volume**

---

## 📊 Example Output

| Ticker | Score | Price  | Vol×20 | %Up1%(20d) | ATR%  |
|--------|-------|--------|--------|------------|-------|
| NVDA   | 5     | 445.67 | 1.7x   | 40%        | 2.3%  |
| AMD    | 4     | 121.33 | 2.1x   | 35%        | 2.0%  |

---

## 🧠 Strategy

1. ✅ Run screener pre-market or shortly after open  
2. 📈 Enter top 3–4 stocks once they show strength intraday  
3. 💰 Exit when price hits **+1%** OR by end of day  

---

## 📂 Project Structure

```

top1/
├── /.streamlit/secrets.toml   # Thresholds, Alpaca keys
├── src/
│   └── screener_app.py              # Main Streamlit app
├── requirements.txt
├── .gitignore
└── README.md

````

---

## 🛠️ Setup Instructions

### 1. Clone the Repo

```bash
git clone https://github.com/yourusername/1percent.git
cd 1percent
````

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Secrets

Create `.env` or `.streamlit/secrets.toml` file:

```toml
# secrets.toml
ATR_PCT_THRESHOLD = 0.02
VOLUME_MULT = 1.5
UP_PCT_DAYS = 0.3
DEFAULT_MIN_SCORE = 3

ALPACA_API_KEY = "your_key"
ALPACA_SECRET_KEY = "your_secret"
```

### 4. ▶️ Run the App

```bash
streamlit run src/screener_app.py
```

---

## ☁️ Deployment Options

* **Streamlit Cloud**: Use `secrets.toml` for credentials
* **Docker**: Convert `.env` to environment variables and build container

---

## 📈 Future Enhancements

* 🧪 Backtest historical picks (dummy trade simulator)
* 🤖 Real Alpaca trade integration
* 📣 Slack/Discord alerts
* 📊 Portfolio analytics dashboard

---

## 💡 Credits

**Created by**: Bhaskar Majji
**Inspired by**: Trend-following + volatility breakout trading systems

---

## 🛡️ Disclaimer

> This is **not financial advice**.
> Use at your own risk. Always test before using real capital.
```

