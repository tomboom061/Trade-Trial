"""Position sizing and the hard daily loss limit."""
import math
import config_orb as config


def position_size(equity: float, entry: float, stop: float) -> int:
    per_share_risk = abs(entry - stop)
    if per_share_risk <= 0:
        return 0
    by_risk = (equity * config.RISK_PER_TRADE) / per_share_risk
    by_cap = (equity * config.MAX_POSITION_PCT) / entry
    return max(0, math.floor(min(by_risk, by_cap)))


class DailyGuard:
    """Tracks the day's P&L; once breached, no more trading today."""

    def __init__(self, start_equity: float):
        self.start_equity = start_equity
        self.trades = 0
        self.halted = False

    def update(self, equity: float) -> bool:
        if equity <= self.start_equity * (1 - config.MAX_DAILY_LOSS):
            self.halted = True
        return self.halted

    def can_trade(self) -> bool:
        return not self.halted and self.trades < config.MAX_TRADES_PER_DAY
