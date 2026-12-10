"""Overnight-hold bot: buy SPY/QQQ/IWM in the closing auction, sell in the next opening auction.

  python overnight.py buy     # run ~15:00 ET: sends market-on-close (CLS) buys
  python overnight.py sell    # run ~08:45 ET: sends market-on-open (OPG) sells, checks they filled
  python overnight.py report  # prints fill cost vs the official open/close for recent trades

Every job checks the market clock first, so holidays, half-days and the
"other" daylight-saving cron slot simply exit without trading.
"""
import os, sys, time, json, datetime as dt
from zoneinfo import ZoneInfo
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, GetOrdersRequest
from alpaca.trading.enums import OrderSide, TimeInForce, QueryOrderStatus
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestTradeRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
import config

ET = ZoneInfo("America/New_York")
KEY, SECRET = os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]
trading = TradingClient(KEY, SECRET, paper=config.PAPER)
data = StockHistoricalDataClient(KEY, SECRET)


def log(msg, **kw):
    print(json.dumps({"t": dt.datetime.now(ET).isoformat(timespec="seconds"), "msg": msg, **kw}, default=str), flush=True)


def minutes_until(ts):
    return (ts - dt.datetime.now(dt.timezone.utc)).total_seconds() / 60


def account():
    acct = trading.get_account()
    log("account", paper=config.PAPER, equity=float(acct.equity), cash=float(acct.cash))
    if not config.PAPER:
        log("LIVE MODE: real money at risk")
    if acct.trading_blocked or acct.account_blocked:
        log("account blocked, exiting"); sys.exit(1)
    return acct


def drawdown_ok(equity):
    try:
        from alpaca.trading.requests import GetPortfolioHistoryRequest
        hist = trading.get_portfolio_history(GetPortfolioHistoryRequest(period="1A", timeframe="1D"))
        peak = max([e for e in hist.equity if e] + [equity])
    except Exception as e:  # history unavailable on a brand-new account
        log("no portfolio history yet", err=str(e)); return True
    dd = 1 - equity / peak
    if dd >= config.MAX_DRAWDOWN:
        log("KILL SWITCH: drawdown limit hit, not buying", drawdown=round(dd, 4), peak=peak); return False
    return True


def held():
    return {p.symbol: p for p in trading.get_all_positions() if p.symbol in config.SYMBOLS}


def buy():
    clock = trading.get_clock()
    if not clock.is_open:
        log("market closed (holiday, weekend or half-day already shut), skipping"); return
    m = minutes_until(clock.next_close)
    if not (10 < m <= 90):
        log("not the buy window for today's close, skipping", mins_to_close=int(m)); return
    if clock.next_close.astimezone(ET).strftime("%H:%M") != "16:00":
        log("half-day, skipping", close=clock.next_close); return
    acct = account()
    if held():
        log("already holding positions (morning sell failed?), not adding more", positions=list(held())); return
    if not drawdown_ok(float(acct.equity)):
        return
    budget = min(float(acct.cash), float(acct.equity)) * config.CASH_USED / len(config.SYMBOLS)
    prices = data.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=config.SYMBOLS))
    for sym in config.SYMBOLS:
        px = float(prices[sym].price)
        qty = int(budget // px)
        if qty <= 0:
            log("budget too small for one share", symbol=sym, price=px); continue
        o = trading.submit_order(MarketOrderRequest(symbol=sym, qty=qty, side=OrderSide.BUY, time_in_force=TimeInForce.CLS))
        log("market-on-close buy sent", symbol=sym, qty=qty, ref_price=px, order_id=o.id)


def sell():
    clock = trading.get_clock()
    pos = held()
    if clock.is_open:
        # fallback slot: the opening auction should have sold everything already
        if pos:
            log("positions still open after the open, selling at market", positions=list(pos))
            for sym in pos:
                trading.close_position(sym)
        else:
            log("flat, nothing to do")
        return
    m = minutes_until(clock.next_open)
    if not (5 < m <= 60):
        log("not the sell window, skipping", mins_to_open=int(m)); return
    if not pos:
        log("no positions to sell"); return
    account()
    for sym, p in pos.items():
        o = trading.submit_order(MarketOrderRequest(symbol=sym, qty=abs(int(float(p.qty))), side=OrderSide.SELL, time_in_force=TimeInForce.OPG))
        log("market-on-open sell sent", symbol=sym, qty=p.qty, order_id=o.id)
    # wait for the open, then make sure we are flat
    time.sleep(max(0, minutes_until(clock.next_open) * 60) + 300)
    left = held()
    if left:
        log("opening auction did not fill everything, selling at market", positions=list(left))
        for sym in left:
            trading.close_position(sym)
    report(days=3)


def report(days=10):
    """Compare fills with the official open/close to measure real cost per order."""
    after = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days + 4)
    orders = trading.get_orders(GetOrdersRequest(status=QueryOrderStatus.CLOSED, after=after, limit=500))
    fills = [o for o in orders if o.filled_at and o.symbol in config.SYMBOLS]
    if not fills:
        log("report: no fills yet"); return
    bars = data.get_stock_bars(StockBarsRequest(symbol_or_symbols=config.SYMBOLS, timeframe=TimeFrame.Day,
                                                start=after, end=dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=20),
                                                feed="sip")).df.reset_index()
    bars["date"] = bars["timestamp"].dt.tz_convert(ET).dt.date
    costs = []
    for o in fills:
        d = o.filled_at.astimezone(ET).date()
        b = bars[(bars.symbol == o.symbol) & (bars.date == d)]
        if b.empty:
            continue
        ref = float(b.iloc[0]["close" if o.side == OrderSide.BUY else "open"])
        px = float(o.filled_avg_price)
        bps = (px - ref) / ref * 1e4 * (1 if o.side == OrderSide.BUY else -1)  # positive = cost
        costs.append(bps)
        log("fill", date=d, symbol=o.symbol, side=str(o.side), tif=str(o.time_in_force), fill=px, official=ref, cost_bps=round(bps, 2))
    if costs:
        avg = sum(costs) / len(costs)
        log("report: average cost per order", bps=round(avg, 2), orders=len(costs))
        if avg > config.COST_ALERT_BPS:
            log("WARNING: cost above 1bp per order; the edge may not survive this")


if __name__ == "__main__":
    {"buy": buy, "sell": sell, "report": report}[sys.argv[1]]()
