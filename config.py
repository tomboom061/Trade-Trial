"""Settings for the overnight-hold strategy."""
import os

# Paper trading unless this is set to exactly the phrase below. It is set nowhere.
LIVE_TRADING_CONFIRM = os.getenv("LIVE_TRADING_CONFIRM", "")
PAPER = LIVE_TRADING_CONFIRM != "I_ACCEPT_REAL_MONEY_RISK"

SYMBOLS = ["SPY", "QQQ", "IWM"]   # equal weight, bought at the close, sold at the open
CASH_USED = 0.97                  # leave a 3% buffer for overnight gaps and rounding
MAX_DRAWDOWN = 0.15               # kill switch: stop buying if equity is 15% below its 1-year peak
COST_ALERT_BPS = 1.0              # warn in the logs if average cost per order goes above 1bp
