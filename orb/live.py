"""Run one trading session against Alpaca.

  python live.py trade     # start before the open; trades until LAST_ENTRY, then exits
  python live.py flatten   # run ~10 min before the close; cancels orders, closes all positions

Positions are placed as bracket orders (stop loss + take profit live at the
broker), so protection keeps working even after this script exits.
"""
import os, sys, time, json, datetime as dt
import pandas as pd
from zoneinfo import ZoneInfo
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, TakeProfitRequest, StopLossRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderClass
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
import config_orb as config
from strategy import check_breakout
from risk import position_size, DailyGuard

ET = ZoneInfo("America/New_York")
KEY, SECRET = os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]
trading = TradingClient(KEY, SECRET, paper=config.PAPER)
data = StockHistoricalDataClient(KEY, SECRET)


def log(msg, **kw):
    print(json.dumps({"t": dt.datetime.now(ET).isoformat(timespec="seconds"), "msg": msg, **kw}), flush=True)


def safety_check():
    acct = trading.get_account()
    log("account", paper=config.PAPER, equity=float(acct.equity), status=str(acct.status))
    if not config.PAPER:
        log("LIVE MODE: real money at risk")
    if acct.trading_blocked or acct.account_blocked:
        log("account blocked, exiting"); sys.exit(1)
    return float(acct.equity)


def today_bars(symbol):
    now = dt.datetime.now(ET)
    start = now.replace(hour=9, minute=30, second=0, microsecond=0)
    req = StockBarsRequest(symbol_or_symbols=symbol, start=start, end=now,
                           timeframe=TimeFrame(config.BAR_MINUTES, TimeFrameUnit.Minute), feed="iex")
    df = data.get_stock_bars(req).df
    if df.empty:
        return df
    df = df.reset_index()
    # drop the still-forming bar
    cutoff = now - dt.timedelta(minutes=config.BAR_MINUTES)
    return df[df["timestamp"] <= cutoff].reset_index(drop=True)


def flatten():
    clock = trading.get_clock()
    if not clock.is_open:
        log("market closed, nothing to flatten"); return
    mins_to_close = (clock.next_close - dt.datetime.now(dt.timezone.utc)).total_seconds() / 60
    if mins_to_close > 25:
        log("close is not near yet, skipping (other DST slot)", mins_to_close=int(mins_to_close)); return
    trading.cancel_orders()
    trading.close_all_positions(cancel_orders=True)
    log("flattened all positions")


def trade():
    clock = trading.get_clock()
    now = dt.datetime.now(dt.timezone.utc)
    if not clock.is_open:
        wait = (clock.next_open - now).total_seconds()
        if wait > 75 * 60:
            log("not a trading day / too early, exiting", next_open=str(clock.next_open)); return
        log("waiting for open", seconds=int(wait))
        time.sleep(max(0, wait) + 5)

    equity = safety_check()
    guard = DailyGuard(equity)
    traded = set()   # one trade per symbol per day keeps it simple
    while True:
        now_et = dt.datetime.now(ET)
        if now_et.strftime("%H:%M") > config.LAST_ENTRY:
            log("past last entry time, exiting; brackets stay active at broker"); break
        eq = float(trading.get_account().equity)
        if guard.update(eq):
            log("DAILY LOSS LIMIT HIT, flattening", equity=eq)
            trading.close_all_positions(cancel_orders=True); break
        if guard.can_trade():
            for sym in config.SYMBOLS:
                if sym in traded:
                    continue
                bars = today_bars(sym)
                if len(bars) < 2:
                    continue
                sig = check_breakout(bars, len(bars) - 1)
                if not sig:
                    continue
                qty = position_size(eq, sig.entry, sig.stop)
                if qty <= 0:
                    continue
                order = MarketOrderRequest(
                    symbol=sym, qty=qty, time_in_force=TimeInForce.DAY,
                    side=OrderSide.BUY if sig.side == "buy" else OrderSide.SELL,
                    order_class=OrderClass.BRACKET,
                    take_profit=TakeProfitRequest(limit_price=round(sig.target, 2)),
                    stop_loss=StopLossRequest(stop_price=round(sig.stop, 2)))
                trading.submit_order(order)
                traded.add(sym); guard.trades += 1
                log("order", symbol=sym, side=sig.side, qty=qty, entry=sig.entry, stop=sig.stop, target=sig.target)
        # sleep to just after the next bar closes
        n = dt.datetime.now(ET)
        secs = (config.BAR_MINUTES - n.minute % config.BAR_MINUTES) * 60 - n.second + 3
        time.sleep(secs)


if __name__ == "__main__":
    {"trade": trade, "flatten": flatten}[sys.argv[1]]()
