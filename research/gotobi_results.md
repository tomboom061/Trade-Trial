# Backtest results (research only, no trading)

Data: HistData.com free 1-minute bars, 2 Jan 2015 to mid-Nov 2026 (2023 files have gaps).
IMPORTANT: HistData timestamps are New York local time WITH daylight saving (checked against the 8:30 ET
US-data spike and the 9:30/16:00 cash open/close). Convert ET->JST as +13h (US summer) / +14h (US winter).
An earlier run on 2026-12-10 assumed fixed EST and was wrong for US-summer dates; numbers below are corrected.
Computation was done in-browser (JS port of gotobi_backtest.py); the Python script's EST note is outdated.

## USD/JPY gotobi: long 07:00 -> 09:55 JST on 5/10/15/20/25 (rolled back), excl. Mondays and month-end
| Period | N | Gross | Net @0.7 | t @0.7 | Win | Net @1.5 | MaxDD @0.7 |
|---|---|---|---|---|---|---|---|
| 2015-2020 | 311 | +4.33 | +3.63 | 3.38 | 64% | +2.83 | 177 |
| 2021-2026 | 304 | +0.92 | +0.22 | 0.16 | 55% | -0.58 | 353 |
| 2015-2026 | 615 | +2.65 | +1.95 | 2.26 | 59% | +1.15 | 353 |
Ordinary non-Monday days same window: 2015-2020 -0.88, 2021-2026 +1.23 (gross).
Month-end into fix: -0.13 (n=140). Month-end fade 09:55 -> 12:00 (short): +4.37 gross, t 2.74, 64% win, n=142;
2015-2020 +3.18 (t 2.10), 2021-2026 +5.60 (t 1.97).

## S&P 500 (HistData SPXUSD) last 30 minutes, 15:30 -> 16:00 ET, bp per trade, 2,686 full days
| Signal | N | Gross | t | Net 1bp |
|---|---|---|---|---|
| Always long | 2686 | -0.68 | -1.36 | -1.68 |
| sign(prev close -> 10:00) | 2686 | -1.31 | -2.65 | -2.31 |
| sign(prev close -> 15:30) | 2686 | -0.13 | -0.26 | -1.13 |
| sign(09:30 -> 15:30) | 2680 | +0.55 | 1.11 | -0.45 |
| same, top third abs signal | 894 | +1.61 | 1.38 | +0.61 |
| sign(15:00 -> 15:30) | 2716 | +0.86 | 1.75 | -0.14 |

## Turn of month (last 3 + first 3 trading days), S&P 500 price only
| Strategy | CAGR | Vol | Sharpe | MaxDD | In market |
|---|---|---|---|---|---|
| Buy & hold | 11.7% | 16.1% | 0.77 | 31.5% | 100% |
| ToM only (2bp round trip) | 4.6% | 8.8% | 0.55 | 12.9% | 28% |
| Other days only | 6.2% | 13.4% | 0.52 | 40.7% | 72% |
ToM days +7.22bp/day vs +3.98 other days (2021-2026: +8.39 vs +3.30).
