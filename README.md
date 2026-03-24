# XRP RSI Trading Bot

An automated bot that buys XRP when it is oversold and sells it when it is overbought, using the RSI (Relative Strength Index) indicator on Binance spot.

**Strategy:** Buy when RSI < 30 (oversold), Sell when RSI > 70 (overbought), Hold otherwise.
**Exchange:** Binance (XRP/USDT spot)
**Mode:** Live trading

---

## Prerequisites

- Python 3.11+
- A Binance account with spot trading enabled
- Binance API key and secret with **"Spot & Margin Trading"** permission enabled
  (do **not** enable withdrawals)

---

## Setup

**1. Clone the repo and install dependencies**

```bash
pip install -r requirements.txt
```

**2. Create your `.env` file**

```bash
cp .env.example .env
```

Open `.env` and fill in your Binance API credentials:

```
BINANCE_API_KEY=your_actual_api_key
BINANCE_API_SECRET=your_actual_api_secret
```

**3. (Optional) Adjust settings in `.env`**

| Variable | Default | Description |
|---|---|---|
| `SYMBOL` | `XRP/USDT` | Trading pair |
| `TRADE_AMOUNT` | `50` | USDT to spend per buy order |
| `RSI_PERIOD` | `14` | Number of candles for RSI calculation |
| `RSI_OVERSOLD` | `30` | Buy when RSI falls to or below this value |
| `RSI_OVERBOUGHT` | `70` | Sell when RSI rises to or above this value |
| `CANDLE_INTERVAL` | `1h` | Candle timeframe (`1m`, `5m`, `15m`, `1h`, `4h`, `1d`, etc.) |
| `CHECK_INTERVAL_SECONDS` | `60` | How often the bot checks the market |

---

## Running the Bot

```bash
python bot.py
```

The bot will log its activity to both the terminal and `bot.log`.

**To stop the bot:** Press `Ctrl+C`.

---

## Example Output

```
2026-03-24 20:00:00  INFO      ============================================================
2026-03-24 20:00:00  INFO      XRP RSI Trading Bot starting up
2026-03-24 20:00:00  INFO      ============================================================
2026-03-24 20:00:00  INFO      Symbol          : XRP/USDT
2026-03-24 20:00:00  INFO      Candle interval : 1h
2026-03-24 20:00:00  INFO      RSI period      : 14
2026-03-24 20:00:00  INFO      RSI oversold    : 30.0  (BUY signal)
2026-03-24 20:00:00  INFO      RSI overbought  : 70.0  (SELL signal)
2026-03-24 20:00:00  INFO      Trade amount    : 50.00 USDT per buy
2026-03-24 20:00:01  INFO      --- Cycle #1 ---
2026-03-24 20:00:02  INFO      Price: $0.5423  |  RSI: 28.41  |  XRP: 0.0000 ($0.00)  |  USDT: 150.00
2026-03-24 20:00:02  INFO      Signal: BUY — RSI=28.41 is oversold. Buying 50.00 USDT of XRP...
2026-03-24 20:00:03  INFO      BUY executed: 92.205 XRP @ avg $0.5422 (cost: $50.00)
```

---

## How It Works

1. Every `CHECK_INTERVAL_SECONDS`, the bot fetches recent XRP/USDT candles from Binance.
2. It calculates the RSI using Wilder's smoothing on the closing prices.
3. It checks your current XRP and USDT balances to determine position.
4. Based on the RSI signal:
   - **RSI ≤ 30 (oversold) + no position + enough USDT** → Market BUY
   - **RSI ≥ 70 (overbought) + holding XRP** → Market SELL (full balance)
   - **Otherwise** → Hold, wait for next cycle
5. All trades are market orders for immediate execution.

---

## File Structure

```
.
├── bot.py           # Main bot loop
├── exchange.py      # Binance API wrapper (ccxt)
├── strategy.py      # RSI calculation and signal logic
├── config.py        # Environment variable loading
├── requirements.txt # Python dependencies
├── .env.example     # Configuration template
└── bot.log          # Trade log (created on first run)
```

---

## Warnings

- **This bot trades with real money.** Start with a small `TRADE_AMOUNT` (e.g. `5`) to verify it works correctly before increasing.
- RSI signals can produce losses in trending markets. No trading strategy is risk-free.
- Never commit your `.env` file to version control — it contains your API keys.
- Make sure your Binance API key does **not** have withdrawal permissions.
