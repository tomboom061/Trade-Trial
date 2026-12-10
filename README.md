# Hands-off overnight trading bot (paper trading)

**Paper trading only.** It cannot touch real money unless `LIVE_TRADING_CONFIRM`
is set to `I_ACCEPT_REAL_MONEY_RISK`, which is deliberately not set anywhere.
Nothing guarantees a profit; this is an experiment, not financial advice.

## Strategy: hold US index ETFs overnight only
Based on the research report "What worked in 2026". Each trading day:
1. ~15:07 ET: send market-on-close buys for SPY, QQQ and IWM, a third of the cash each (3% kept as buffer).
2. Next morning ~08:47 ET: send market-on-open sells for all three. After the open it checks it is flat, and sells at market if the auction missed anything.
3. Holidays and half-days are skipped using the broker's market clock.

Two orders per symbol per day, filled in the official auctions to keep costs near 0.5bp. Positions are held across two dates, so this is not "pattern day trading".

## Safety limits
| Rule | Value |
|---|---|
| Mode | Paper only |
| Cash used | 97%, no margin, no shorting |
| Kill switch | Stops buying if equity is 15% below its 1-year peak |
| Duplicate guard | Won't buy if yesterday's positions are still open |
| Cost watch | Logs cost per order vs the official open/close, warns above 1bp |

## Schedule (GitHub Actions, `.github/workflows/trade.yml`)
| Job | US Eastern | Perth (AWST), Nov to Mar | Perth, Mar to Nov |
|---|---|---|---|
| Sell at the open | 08:47 (fills 09:30) | 9:47pm (fills 10:30pm) | 8:47pm (fills 9:30pm) |
| Buy at the close | 15:07 (fills 16:00) | 4:07am (fills 5:00am) | 3:07am (fills 4:00am) |

## Setup
1. Free Alpaca account, switch to Paper, generate API keys.
2. GitHub repo Settings > Secrets and variables > Actions: add `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`.
3. Actions tab > backtest > Run workflow, to check the history.
4. Actions tab > overnight-paper-trading > Run workflow with `report` to test the keys. The schedule then runs by itself.

## Files
- `overnight.py` the live bot (`buy`, `sell`, `report`)
- `backtest_overnight.py` historical check with Alpaca daily bars
- `config.py` settings
- `orb/` the earlier opening-range breakout day-trading strategy, kept for reference
- `research/` research notes
