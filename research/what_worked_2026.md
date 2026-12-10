# What worked in 2026 (research run 2026-12-10, research only)
Report (Claude Doc): https://claude.ai/artifact/YXtjZGD3SSpzSdHP3c9YBg
Data: Yahoo daily OHLC+adj (~130 ETFs/indexes, 2000 to 2026-12-09), Binance 1h BTC/ETH 2018+, Yahoo 1h ES/NQ/RTY futures Jul 2024+.
All computed in-browser (Claude browser on Thomas's PC, JS). browser_backtest_lib.js = the daily backtest helper.
Signals use data to close t, trade at close t+1 (lag 2) for ETF strategies.

## Overnight hold, equal-weight SPY/QQQ/IWM, buy MOC sell MOO, 0.5bp per order
| Period | Overnight | Buy&hold | Daytime only |
|---|---|---|---|
| 2026 | +10.8% (MDD 9.3) | +8.7% (MDD 14.4) | -4.2% |
| 2009-2025 | 8.8%/yr (MDD 28.6) | 15.8%/yr (MDD 34.2) | 3.8%/yr |
| 2000-2008 | 5.4%/yr | -3.9%/yr | -11.1%/yr |
Costs: 2026 gross +13.5, 1bp/order +8.2, 3bp/order -1.5. Positive after costs 21/26 years (neg: 2001, 2002, 2008, 2016, 2022).
Yahoo 2026 overnight/day totals matched Nasdaq.com (api.nasdaq.com historical) within 0.02pp.

## Futures, hold 02:00-06:00 New York time (European open), avg of ES/NQ/RTY, 0.5bp/side
Jul 2024-Dec 2026: +13.3% total, Sharpe ~1.0, vol 5.6%, MDD 3.3%. 2025 +6.0%, 2026 +4.9%. Positive every year for each contract.
Consistent with Bondarenko & Muravyev (JFQA 2023). Only 2.4y of hourly data.

## Other 2026 results
- SG CTA index +15.7% to Q3; DBMF +13.7% YTD. DIY ETF trend following 0 to +8%. Commodity-only TF +22% but negative 2008-2020.
- BTC/ETH SMA filter: -11% to +23% by setting (ensemble +2%) vs -45% B&H.
- XS momentum top3/5: +1 to +17%, 27-36% DD. RSI2 dip-buying inconsistent. Vol-managed SPY +2% vs +6%. Crypto hour-of-day: noise.
## Risk: Nasdaq/NYSE Arca 23/5 overnight session started ~2026-12-06.
