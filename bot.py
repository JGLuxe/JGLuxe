"""
XRP/USDT RSI Trading Bot — Binance

Buys XRP when RSI is oversold (< threshold), sells when overbought (> threshold).
Runs continuously until stopped with Ctrl+C.

Usage:
    python bot.py
"""

import json
import logging
import sys
import time
from datetime import datetime, timezone

import ccxt

from config import load_config
from exchange import BinanceExchange
from strategy import calculate_rsi, get_signal

TRADES_FILE = "trades.jsonl"


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def setup_logging():
    fmt = "%(asctime)s  %(levelname)-8s  %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        datefmt=datefmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("bot.log"),
        ],
    )


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Trade history logging
# ---------------------------------------------------------------------------

def _record_trade(side: str, amount: float, price: float, value: float):
    """Append one trade record to trades.jsonl for the dashboard to read."""
    key = "cost" if side == "BUY" else "proceeds"
    entry = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "side": side,
        "amount": round(amount, 6),
        "price": round(price, 6),
        key: round(value, 4),
    }
    with open(TRADES_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")


# ---------------------------------------------------------------------------
# Bot logic
# ---------------------------------------------------------------------------

def run():
    setup_logging()
    logger.info("=" * 60)
    logger.info("XRP RSI Trading Bot starting up")
    logger.info("=" * 60)

    try:
        cfg = load_config()
    except ValueError as e:
        logger.error("Configuration error: %s", e)
        sys.exit(1)

    symbol = cfg["symbol"]
    trade_amount = cfg["trade_amount"]
    rsi_period = cfg["rsi_period"]
    rsi_oversold = cfg["rsi_oversold"]
    rsi_overbought = cfg["rsi_overbought"]
    candle_interval = cfg["candle_interval"]
    check_interval = cfg["check_interval"]
    candle_limit = rsi_period + 50  # fetch extra candles so RSI is well-seeded

    logger.info("Symbol          : %s", symbol)
    logger.info("Candle interval : %s", candle_interval)
    logger.info("RSI period      : %d", rsi_period)
    logger.info("RSI oversold    : %.1f  (BUY signal)", rsi_oversold)
    logger.info("RSI overbought  : %.1f  (SELL signal)", rsi_overbought)
    logger.info("Trade amount    : %.2f USDT per buy", trade_amount)
    logger.info("Check interval  : %ds", check_interval)
    logger.info("=" * 60)

    exchange = BinanceExchange(cfg["api_key"], cfg["api_secret"])

    # Derive the base asset name from the symbol (e.g. "XRP" from "XRP/USDT")
    base_asset = symbol.split("/")[0]
    quote_asset = symbol.split("/")[1]

    iteration = 0

    while True:
        iteration += 1
        logger.info("--- Cycle #%d ---", iteration)

        try:
            # 1. Fetch candles
            ohlcv = exchange.fetch_ohlcv(symbol, candle_interval, limit=candle_limit)
            if not ohlcv:
                logger.warning("No candle data returned — skipping cycle.")
                time.sleep(check_interval)
                continue

            closes = [candle[4] for candle in ohlcv]
            current_price = closes[-1]

            # 2. Calculate RSI
            rsi = calculate_rsi(closes, rsi_period)

            # 3. Fetch balances
            xrp_balance = exchange.fetch_balance(base_asset)
            usdt_balance = exchange.fetch_balance(quote_asset)
            xrp_value_usdt = xrp_balance * current_price

            # 4. Determine current position
            # Consider "in position" if XRP holdings are worth more than $1
            in_position = xrp_value_usdt > 1.0

            logger.info(
                "Price: $%.4f  |  RSI: %.2f  |  %s: %.4f ($%.2f)  |  %s: %.2f",
                current_price, rsi,
                base_asset, xrp_balance, xrp_value_usdt,
                quote_asset, usdt_balance,
            )

            # 5. Get signal and execute
            signal = get_signal(rsi, rsi_oversold, rsi_overbought)

            if signal == "BUY":
                if in_position:
                    logger.info("Signal: BUY — already holding %s, skipping.", base_asset)
                elif usdt_balance < trade_amount:
                    logger.warning(
                        "Signal: BUY — insufficient %s balance (%.2f < %.2f), skipping.",
                        quote_asset, usdt_balance, trade_amount,
                    )
                else:
                    logger.info("Signal: BUY — RSI=%.2f is oversold. Buying %.2f %s of %s...",
                                rsi, trade_amount, quote_asset, base_asset)
                    order = exchange.buy_market(symbol, trade_amount)
                    filled = order.get("filled", 0)
                    cost = order.get("cost", trade_amount)
                    avg_price = order.get("average", current_price)
                    logger.info("BUY executed: %s %s @ avg $%s (cost: $%s)",
                                filled, base_asset, avg_price, cost)
                    _record_trade("BUY", float(filled or 0), float(avg_price or current_price), float(cost or trade_amount))

            elif signal == "SELL":
                if not in_position:
                    logger.info("Signal: SELL — not holding %s, skipping.", base_asset)
                else:
                    logger.info("Signal: SELL — RSI=%.2f is overbought. Selling %.6f %s...",
                                rsi, xrp_balance, base_asset)
                    order = exchange.sell_market(symbol, xrp_balance)
                    filled = order.get("filled", xrp_balance)
                    proceeds = order.get("cost", 0)
                    avg_price = order.get("average", current_price)
                    logger.info("SELL executed: %s %s @ avg $%s (received: $%s)",
                                filled, base_asset, avg_price, proceeds)
                    _record_trade("SELL", float(filled or xrp_balance), float(avg_price or current_price), float(proceeds or 0))

            else:
                logger.info("Signal: HOLD — RSI=%.2f is neutral (%.1f–%.1f).",
                            rsi, rsi_oversold, rsi_overbought)

        except ccxt.AuthenticationError as e:
            logger.error("Authentication failed — check your API key/secret: %s", e)
            sys.exit(1)

        except ccxt.InsufficientFunds as e:
            logger.error("Insufficient funds: %s — skipping this cycle.", e)

        except ccxt.NetworkError as e:
            logger.error("Network error: %s — will retry next cycle.", e)

        except ccxt.RateLimitExceeded as e:
            logger.warning("Rate limit exceeded: %s — sleeping 60s extra.", e)
            time.sleep(60)

        except ccxt.BaseError as e:
            logger.error("Exchange error: %s — skipping this cycle.", e)

        except ValueError as e:
            logger.error("Strategy error: %s — skipping this cycle.", e)

        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received. Shutting down bot.")
            break

        except Exception as e:
            logger.exception("Unexpected error: %s — skipping this cycle.", e)

        logger.info("Sleeping %ds until next cycle...", check_interval)
        time.sleep(check_interval)

    logger.info("Bot stopped.")


if __name__ == "__main__":
    run()
