"""All tunable settings in one place."""
import os

# Safety: the bot refuses to run against a live account unless this is set
# to exactly "I_ACCEPT_REAL_MONEY_RISK". Leave it unset for paper trading.
LIVE_TRADING_CONFIRM = os.getenv("LIVE_TRADING_CONFIRM", "")
PAPER = LIVE_TRADING_CONFIRM != "I_ACCEPT_REAL_MONEY_RISK"

SYMBOLS = ["SPY", "QQQ"]          # liquid ETFs, tight spreads
BAR_MINUTES = 5
OPENING_RANGE_MIN = 15            # first 15 min define the range
LAST_ENTRY = "11:30"              # no new trades after this (US/Eastern)
FLATTEN_AT = "15:50"              # close everything before the bell

RISK_PER_TRADE = 0.005            # risk 0.5% of equity per trade
MAX_DAILY_LOSS = 0.02             # hard stop: -2% on the day -> flatten, stop
MAX_TRADES_PER_DAY = 4
MAX_POSITION_PCT = 0.25           # never more than 25% of equity in one symbol
REWARD_RISK = 2.0                 # take profit at 2x the stop distance
