import pandas as pd


def calculate_rsi(closes: list, period: int = 14) -> float:
    """
    Calculate RSI using Wilder's smoothing (matches TradingView / standard RSI).

    Args:
        closes: List of closing prices (oldest first).
        period: RSI lookback period (default 14).

    Returns:
        The most recent RSI value as a float (0–100).

    Raises:
        ValueError: If there are not enough data points.
    """
    if len(closes) < period + 1:
        raise ValueError(
            f"Not enough candles to calculate RSI. Need at least {period + 1}, got {len(closes)}."
        )

    series = pd.Series(closes, dtype=float)
    delta = series.diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    # Wilder's smoothing: EWM with alpha = 1/period, adjust=False
    avg_gain = gains.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / period, adjust=False).mean()

    last_avg_loss = avg_loss.iloc[-1]
    if last_avg_loss == 0:
        return 100.0

    rs = avg_gain.iloc[-1] / last_avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(rsi, 2)


def calculate_rsi_series(closes: list, period: int = 14) -> list:
    """
    Calculate RSI for every candle in `closes`.

    Returns a list of the same length as `closes`. Entries before index `period`
    are None (not enough history). All other entries are rounded RSI floats.
    """
    if len(closes) <= period:
        return [None] * len(closes)

    series = pd.Series(closes, dtype=float)
    delta = series.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / period, adjust=False).mean()

    with pd.option_context("mode.use_inf_as_na", True):
        rs = (avg_gain / avg_loss.replace(0, float("nan"))).fillna(float("inf"))

    rsi_vals = 100.0 - (100.0 / (1.0 + rs))

    result = []
    for i, v in enumerate(rsi_vals):
        if i < period:
            result.append(None)
        elif pd.isna(v):
            result.append(None)
        else:
            result.append(round(float(v), 2))
    return result


def get_signal(rsi: float, oversold: float = 30.0, overbought: float = 70.0) -> str:
    """
    Return "BUY", "SELL", or "HOLD" based on RSI thresholds.

    Args:
        rsi: Current RSI value.
        oversold: RSI level below which to buy (default 30).
        overbought: RSI level above which to sell (default 70).

    Returns:
        "BUY", "SELL", or "HOLD"
    """
    if rsi <= oversold:
        return "BUY"
    if rsi >= overbought:
        return "SELL"
    return "HOLD"
