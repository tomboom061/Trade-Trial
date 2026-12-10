"""Backtest: buy at the close, sell at the next open, equal weight SPY/QQQ/IWM.

  python backtest_overnight.py --start 2016-01-01 --cost-bps 0.5
Uses Alpaca daily bars (needs API keys). Prices are not dividend-adjusted,
so results run slightly below the research report's figures.
"""
import os, argparse
import pandas as pd
import config


def load(start):
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    from alpaca.data.enums import Adjustment
    c = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
    df = c.get_stock_bars(StockBarsRequest(symbol_or_symbols=config.SYMBOLS, timeframe=TimeFrame.Day,
                                           start=pd.Timestamp(start, tz="UTC"),
                                           end=pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=20),
                                           adjustment=Adjustment.SPLIT, feed="sip")).df
    return df.reset_index()


def run(df, cost_bps):
    df["date"] = df["timestamp"].dt.date
    o = df.pivot(index="date", columns="symbol", values="open")
    c = df.pivot(index="date", columns="symbol", values="close")
    night = (o / c.shift(1) - 1).mean(axis=1).dropna() - 2 * cost_bps / 1e4
    day = (c / o - 1).mean(axis=1).dropna()
    hold = (c / c.shift(1) - 1).mean(axis=1).dropna()
    out = {}
    for name, r in [("overnight (after costs)", night), ("daytime only", day), ("buy and hold", hold)]:
        eq = (1 + r).cumprod()
        out[name] = r
        yrs = len(r) / 252
        print(f"{name:24s} total {eq.iloc[-1]-1:+.1%}  per year {eq.iloc[-1]**(1/yrs)-1:+.1%}  "
              f"worst drop {(eq/eq.cummax()-1).min():.1%}")
    by_year = pd.DataFrame(out).groupby(lambda d: d.year).apply(lambda x: (1 + x).prod() - 1)
    print("\nBy year:\n", by_year.map(lambda v: f"{v:+.1%}").to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--cost-bps", type=float, default=0.5)
    a = ap.parse_args()
    run(load(a.start), a.cost_bps)
