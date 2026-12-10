"""Backtest the strategy on 5-minute bars.

Usage:
  python backtest.py --alpaca --start 2023-01-01 --end 2026-11-30   # needs API keys
  python backtest.py --csv bars.csv     # columns: timestamp,symbol,open,high,low,close,volume
"""
import argparse
import pandas as pd
import config_orb as config
from strategy import check_breakout
from risk import position_size

SLIPPAGE = 0.0002   # 2 bps per side, deliberately pessimistic


def load_alpaca(start, end):
    import os
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    client = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
    req = StockBarsRequest(symbol_or_symbols=config.SYMBOLS,
                           timeframe=TimeFrame(config.BAR_MINUTES, TimeFrameUnit.Minute),
                           start=pd.Timestamp(start, tz="America/New_York"),
                           end=pd.Timestamp(end, tz="America/New_York"), feed="iex")
    return client.get_stock_bars(req).df.reset_index()


def prepare(df):
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("America/New_York")
    t = df["timestamp"].dt.strftime("%H:%M")
    df = df[(t >= "09:30") & (t < "16:00")].copy()
    df["date"] = df["timestamp"].dt.date
    return df.sort_values(["timestamp", "symbol"])


def run(df, start_equity=10_000.0):
    equity = start_equity
    trades, daily = [], []
    for date, day in df.groupby("date"):
        day_start = equity
        n_trades, halted = 0, False
        for sym, bars in day.groupby("symbol"):
            bars = bars.reset_index(drop=True)
            pos, done = None, False   # one trade per symbol per day, same as live
            for i in range(len(bars)):
                bar = bars.iloc[i]
                hhmm = bar["timestamp"].strftime("%H:%M")
                if pos:
                    side, qty, entry, stop, target = pos
                    exit_px = None
                    if side == "buy":
                        if bar["low"] <= stop: exit_px = stop
                        elif bar["high"] >= target: exit_px = target
                    else:
                        if bar["high"] >= stop: exit_px = stop
                        elif bar["low"] <= target: exit_px = target
                    if exit_px is None and hhmm >= config.FLATTEN_AT:
                        exit_px = bar["close"]
                    if exit_px is not None:
                        sign = 1 if side == "buy" else -1
                        fill = exit_px * (1 - sign * SLIPPAGE)
                        pnl = sign * (fill - entry) * qty
                        equity += pnl
                        trades.append(dict(date=date, symbol=sym, side=side, qty=qty, entry=entry, exit=fill, pnl=pnl))
                        pos, done = None, True
                        if equity <= day_start * (1 - config.MAX_DAILY_LOSS):
                            halted = True
                    continue
                if done or halted or n_trades >= config.MAX_TRADES_PER_DAY or hhmm > config.LAST_ENTRY:
                    continue
                sig = check_breakout(bars, i)
                if sig:
                    qty = position_size(equity, sig.entry, sig.stop)
                    if qty > 0:
                        sign = 1 if sig.side == "buy" else -1
                        pos = (sig.side, qty, sig.entry * (1 + sign * SLIPPAGE), sig.stop, sig.target)
                        n_trades += 1
            # (any position still open at end of data is closed at last close)
            if pos:
                side, qty, entry, *_ = pos
                sign = 1 if side == "buy" else -1
                pnl = sign * (bars.iloc[-1]["close"] - entry) * qty
                equity += pnl
                trades.append(dict(date=date, symbol=sym, side=side, qty=qty, entry=entry, exit=bars.iloc[-1]["close"], pnl=pnl))
        daily.append(dict(date=date, equity=equity, pnl=equity - day_start))
    return pd.DataFrame(trades), pd.DataFrame(daily)


def report(trades, daily, start_equity=10_000.0):
    if trades.empty:
        print("No trades."); return
    eq = daily["equity"]
    dd = (eq / eq.cummax() - 1).min()
    rets = daily["pnl"] / (eq - daily["pnl"])
    sharpe = rets.mean() / rets.std() * (252 ** 0.5) if rets.std() > 0 else 0
    wins = trades[trades.pnl > 0]
    print(f"Days: {len(daily)}  Trades: {len(trades)}  Win rate: {len(wins)/len(trades):.1%}")
    print(f"Total return: {eq.iloc[-1]/start_equity-1:.2%}  Max drawdown: {dd:.2%}  Sharpe: {sharpe:.2f}")
    print(f"Worst day: {daily.pnl.min():.2f}  Best day: {daily.pnl.max():.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv"); ap.add_argument("--alpaca", action="store_true")
    ap.add_argument("--start", default="2023-01-01"); ap.add_argument("--end", default="2026-11-30")
    a = ap.parse_args()
    raw = pd.read_csv(a.csv) if a.csv else load_alpaca(a.start, a.end)
    t, d = run(prepare(raw))
    report(t, d)
    t.to_csv("backtest_trades.csv", index=False); d.to_csv("backtest_daily.csv", index=False)
