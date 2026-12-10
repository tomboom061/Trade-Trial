"""Opening-range breakout: pure logic, no broker calls, so backtest == live."""
from dataclasses import dataclass
import pandas as pd
import config_orb as config


@dataclass
class Signal:
    side: str        # "buy" or "sell"
    entry: float
    stop: float
    target: float


def opening_range(day_bars: pd.DataFrame):
    n = config.OPENING_RANGE_MIN // config.BAR_MINUTES
    if len(day_bars) < n:
        return None
    first = day_bars.iloc[:n]
    return first["high"].max(), first["low"].min()


def check_breakout(day_bars: pd.DataFrame, idx: int):
    """Signal on the close of bar idx, or None."""
    n = config.OPENING_RANGE_MIN // config.BAR_MINUTES
    if idx < n:
        return None
    rng = opening_range(day_bars)
    if rng is None:
        return None
    hi, lo = rng
    width = hi - lo
    if width <= 0:
        return None
    bar = day_bars.iloc[idx]
    prev = day_bars.iloc[idx - 1]
    if bar["close"] > hi and prev["close"] <= hi:
        stop = max(lo, bar["close"] - width)
        r = bar["close"] - stop
        return Signal("buy", bar["close"], stop, bar["close"] + config.REWARD_RISK * r)
    if bar["close"] < lo and prev["close"] >= lo:
        stop = min(hi, bar["close"] + width)
        r = stop - bar["close"]
        return Signal("sell", bar["close"], stop, bar["close"] - config.REWARD_RISK * r)
    return None
