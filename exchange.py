import time
import logging

import ccxt

logger = logging.getLogger(__name__)

_RETRY_DELAYS = [2, 4, 8]  # seconds between retries


class BinanceExchange:
    def __init__(self, api_key: str, api_secret: str):
        self._exchange = ccxt.binance({
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
            "options": {
                "defaultType": "spot",
            },
        })

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 100) -> list:
        """Fetch OHLCV candles. Each entry: [timestamp, open, high, low, close, volume]."""
        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            try:
                if delay:
                    time.sleep(delay)
                return self._exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            except (ccxt.NetworkError, ccxt.RequestTimeout) as e:
                if attempt == len(_RETRY_DELAYS):
                    raise
                logger.warning("Network error fetching OHLCV (attempt %d): %s — retrying in %ds", attempt + 1, e, _RETRY_DELAYS[attempt])
        return []  # unreachable

    def fetch_balance(self, asset: str) -> float:
        """Return the free (available) balance for a given asset (e.g. 'XRP' or 'USDT')."""
        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            try:
                if delay:
                    time.sleep(delay)
                balance = self._exchange.fetch_balance()
                return float(balance.get("free", {}).get(asset, 0.0))
            except (ccxt.NetworkError, ccxt.RequestTimeout) as e:
                if attempt == len(_RETRY_DELAYS):
                    raise
                logger.warning("Network error fetching balance (attempt %d): %s — retrying in %ds", attempt + 1, e, _RETRY_DELAYS[attempt])
        return 0.0  # unreachable

    def buy_market(self, symbol: str, usdt_amount: float) -> dict:
        """Place a market BUY order spending exactly `usdt_amount` USDT."""
        logger.info("Placing market BUY: spending %.2f USDT on %s", usdt_amount, symbol)
        order = self._exchange.create_market_buy_order(
            symbol,
            amount=None,
            params={"quoteOrderQty": usdt_amount},
        )
        return order

    def sell_market(self, symbol: str, xrp_amount: float) -> dict:
        """Place a market SELL order for the given XRP amount."""
        logger.info("Placing market SELL: %.6f %s", xrp_amount, symbol)
        order = self._exchange.create_market_sell_order(symbol, xrp_amount)
        return order
