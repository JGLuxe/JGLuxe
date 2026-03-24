"""
XRP RSI Trading Bot — Web Dashboard

Run with:
    python dashboard.py

Then open http://localhost:5000 in your browser.
The dashboard can also start/stop the bot process.
"""

import json
import os
import subprocess
import sys
import threading
import time

import ccxt
from flask import Flask, jsonify, render_template, request

from config import load_config
from strategy import calculate_rsi, calculate_rsi_series

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Bot process management
# ---------------------------------------------------------------------------

_bot_process = None
_bot_lock = threading.Lock()


def _bot_running() -> bool:
    global _bot_process
    return _bot_process is not None and _bot_process.poll() is None


# ---------------------------------------------------------------------------
# Simple in-memory cache (avoids hammering Binance on every poll)
# ---------------------------------------------------------------------------

_cache: dict = {}
_CACHE_TTL = 25  # seconds


def _cached(key: str, fn, ttl: int = _CACHE_TTL):
    now = time.time()
    entry = _cache.get(key)
    if entry and now - entry["ts"] < ttl:
        return entry["data"], None
    try:
        data = fn()
        _cache[key] = {"ts": now, "data": data}
        return data, None
    except Exception as e:
        return None, str(e)


# ---------------------------------------------------------------------------
# Exchange helpers
# ---------------------------------------------------------------------------

def _make_exchange():
    cfg = load_config()
    return ccxt.binance({
        "apiKey": cfg["api_key"],
        "secret": cfg["api_secret"],
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    }), cfg


# ---------------------------------------------------------------------------
# Trade history
# ---------------------------------------------------------------------------

TRADES_FILE = "trades.jsonl"


def _load_trades() -> list:
    trades = []
    try:
        with open(TRADES_FILE) as f:
            for line in f:
                line = line.strip()
                if line:
                    trades.append(json.loads(line))
    except FileNotFoundError:
        pass
    return trades


def _calc_pnl(trades: list) -> dict:
    completed = []
    pending_buy = None

    for t in trades:
        if t["side"] == "BUY":
            pending_buy = t.get("cost", 0)
        elif t["side"] == "SELL" and pending_buy is not None:
            profit = t.get("proceeds", 0) - pending_buy
            pct = (profit / pending_buy * 100) if pending_buy else 0
            completed.append({"profit": profit, "pct": pct})
            pending_buy = None

    total = sum(c["profit"] for c in completed)
    wins = sum(1 for c in completed if c["profit"] > 0)
    losses = len(completed) - wins

    return {
        "total_pnl": round(total, 4),
        "completed_trades": len(completed),
        "winning_trades": wins,
        "losing_trades": losses,
        "win_rate": round(wins / len(completed) * 100, 1) if completed else 0,
    }


# ---------------------------------------------------------------------------
# Routes — pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------

@app.route("/api/status")
def api_status():
    try:
        exchange, cfg = _make_exchange()
        symbol = cfg["symbol"]
        period = cfg["rsi_period"]

        def fetch():
            ohlcv = exchange.fetch_ohlcv(symbol, cfg["candle_interval"], limit=period + 20)
            closes = [c[4] for c in ohlcv]
            price = closes[-1]
            rsi = calculate_rsi(closes, period)
            bal = exchange.fetch_balance()
            base, quote = symbol.split("/")
            return {
                "price": price,
                "rsi": rsi,
                "xrp_balance": float(bal.get("free", {}).get(base, 0)),
                "usdt_balance": float(bal.get("free", {}).get(quote, 0)),
            }

        data, err = _cached("status", fetch)
        if err:
            return jsonify({"error": err}), 500

        data["running"] = _bot_running()
        data["symbol"] = cfg["symbol"]
        data["rsi_oversold"] = cfg["rsi_oversold"]
        data["rsi_overbought"] = cfg["rsi_overbought"]
        return jsonify(data)

    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/chart")
def api_chart():
    """Returns candlestick data and RSI series in one request."""
    try:
        exchange, cfg = _make_exchange()
        symbol = cfg["symbol"]
        period = cfg["rsi_period"]

        def fetch():
            ohlcv = exchange.fetch_ohlcv(symbol, cfg["candle_interval"], limit=100)
            closes = [c[4] for c in ohlcv]
            rsi_vals = calculate_rsi_series(closes, period)
            candles = [
                {
                    "time": c[0] // 1000,
                    "open": c[1],
                    "high": c[2],
                    "low": c[3],
                    "close": c[4],
                }
                for c in ohlcv
            ]
            rsi_series = [
                {"time": ohlcv[i][0] // 1000, "value": v}
                for i, v in enumerate(rsi_vals)
                if v is not None
            ]
            return {"candles": candles, "rsi": rsi_series}

        data, err = _cached("chart", fetch, ttl=60)
        if err:
            return jsonify({"error": err}), 500
        return jsonify(data)

    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/trades")
def api_trades():
    trades = _load_trades()
    # Return newest first
    return jsonify(list(reversed(trades)))


@app.route("/api/pnl")
def api_pnl():
    trades = _load_trades()
    return jsonify(_calc_pnl(trades))


# ---------------------------------------------------------------------------
# Routes — bot control
# ---------------------------------------------------------------------------

@app.route("/api/bot/start", methods=["POST"])
def api_bot_start():
    global _bot_process
    with _bot_lock:
        if _bot_running():
            return jsonify({"status": "already_running"})
        _bot_process = subprocess.Popen(
            [sys.executable, "bot.py"],
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        return jsonify({"status": "started", "pid": _bot_process.pid})


@app.route("/api/bot/stop", methods=["POST"])
def api_bot_stop():
    global _bot_process
    with _bot_lock:
        if not _bot_running():
            return jsonify({"status": "not_running"})
        _bot_process.terminate()
        try:
            _bot_process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _bot_process.kill()
        _bot_process = None
        return jsonify({"status": "stopped"})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.getenv("DASHBOARD_PORT", "5000"))
    print(f"Dashboard running at http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
