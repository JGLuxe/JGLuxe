import os
from dotenv import load_dotenv

load_dotenv()


def load_config() -> dict:
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    if not api_key or api_key == "your_api_key_here":
        raise ValueError("BINANCE_API_KEY is not set. Copy .env.example to .env and fill in your credentials.")
    if not api_secret or api_secret == "your_api_secret_here":
        raise ValueError("BINANCE_API_SECRET is not set. Copy .env.example to .env and fill in your credentials.")

    return {
        "api_key": api_key,
        "api_secret": api_secret,
        "symbol": os.getenv("SYMBOL", "XRP/USDT").strip(),
        "trade_amount": float(os.getenv("TRADE_AMOUNT", "50")),
        "rsi_period": int(os.getenv("RSI_PERIOD", "14")),
        "rsi_oversold": float(os.getenv("RSI_OVERSOLD", "30")),
        "rsi_overbought": float(os.getenv("RSI_OVERBOUGHT", "70")),
        "candle_interval": os.getenv("CANDLE_INTERVAL", "1h").strip(),
        "check_interval": int(os.getenv("CHECK_INTERVAL_SECONDS", "60")),
    }
