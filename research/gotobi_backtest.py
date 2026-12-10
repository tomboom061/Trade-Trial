"""USD/JPY gotobi backtest (research only, no trading).

Data: HistData.com "Generic ASCII" 1-minute USD/JPY bars (bid), zip or csv files in one folder.
Line format: YYYYMMDD HHMMSS;open;high;low;close;vol  with time in New York local time INCLUDING daylight saving (verified against
the 8:30 ET US-data spike), so UTC = ET + 4h in US summer, + 5h in US winter.

Trades tested on every Japanese business day, split into gotobi vs ordinary days:
  A: long 07:00 JST -> 09:55 JST (into the Tokyo fix)
  A8: long 08:00 JST -> 09:55 JST
  B: short 09:55 JST -> 12:00 JST (fade after the fix)
Gotobi = 5th, 10th, 15th, 20th, 25th and last day of month; if that is not a JP business day,
it rolls back to the previous business day.

Usage: python gotobi_backtest.py DATA_DIR OUT_DIR [--cost-pips 0.7]
"""
import argparse, csv, io, math, os, sys, zipfile
from collections import defaultdict
from datetime import datetime, timedelta, date
import holidays

PIP = 0.01


def us_dst(et):
    """True if a New York local time falls in US daylight saving (2nd Sun Mar 2am to 1st Sun Nov 2am)."""
    y = et.year
    mar = datetime(y, 3, 8 + (6 - datetime(y, 3, 1).weekday()) % 7, 2)
    nov = datetime(y, 11, 1 + (6 - datetime(y, 11, 1).weekday()) % 7, 2)
    return mar <= et < nov


def load_bars(data_dir):
    bars = {}  # utc datetime (minute) -> close
    def parse(fh):
        for line in fh:
            line = line.strip()
            if not line:
                continue
            p = line.split(';')
            if len(p) < 5:
                continue
            try:
                et = datetime.strptime(p[0], '%Y%m%d %H%M%S')
                t = et + timedelta(hours=4 if us_dst(et) else 5)
                bars[t] = float(p[4])
            except ValueError:
                continue
    for name in sorted(os.listdir(data_dir)):
        path = os.path.join(data_dir, name)
        if name.lower().endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                for inner in z.namelist():
                    if inner.lower().endswith('.csv'):
                        with z.open(inner) as f:
                            parse(io.TextIOWrapper(f, encoding='utf-8', errors='ignore'))
        elif name.lower().endswith('.csv'):
            with open(path, encoding='utf-8', errors='ignore') as f:
                parse(f)
    return bars


def price_at(bars, t, lookback=10):
    """Close of the last bar at or before t, within lookback minutes."""
    for k in range(lookback + 1):
        v = bars.get(t - timedelta(minutes=k))
        if v is not None:
            return v
    return None


def jp_business_days(start, end):
    jp = holidays.country_holidays('JP', years=range(start.year, end.year + 1))
    d, out = start, []
    while d <= end:
        bank_hol = (d.month == 12 and d.day == 31) or (d.month == 1 and d.day <= 3)
        if d.weekday() < 5 and d not in jp and not bank_hol:
            out.append(d)
        d += timedelta(days=1)
    return out


def gotobi_set(bdays):
    bset = set(bdays)
    first, last = bdays[0], bdays[-1]
    tags = {}
    y, m = first.year, first.month
    while (y, m) <= (last.year, last.month):
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        month_end = nxt - timedelta(days=1)
        for day, tag in [(5, 'gotobi'), (10, 'gotobi'), (15, 'gotobi'), (20, 'gotobi'), (25, 'gotobi'), (month_end.day, 'month_end')]:
            d = date(y, m, day)
            while d not in bset and d >= first:
                d -= timedelta(days=1)
            if d in bset:
                tags[d] = 'month_end' if tag == 'month_end' or tags.get(d) == 'month_end' else 'gotobi'
        y, m = nxt.year, nxt.month
    return tags


def utc_of_jst(d, hh, mm):
    return datetime(d.year, d.month, d.day, hh, mm) - timedelta(hours=9)


def stats(xs):
    n = len(xs)
    if n == 0:
        return dict(n=0)
    mean = sum(xs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    wins = sum(1 for x in xs if x > 0)
    gp = sum(x for x in xs if x > 0); gl = -sum(x for x in xs if x < 0)
    eq = peak = mdd = 0.0
    for x in xs:
        eq += x; peak = max(peak, eq); mdd = max(mdd, peak - eq)
    return dict(n=n, mean=mean, t=(mean / (sd / math.sqrt(n)) if sd > 0 else 0.0), win=wins / n,
                pf=(gp / gl if gl > 0 else float('inf')), total=sum(xs), mdd=mdd)


def fmt(s):
    if s['n'] == 0:
        return '| 0 | | | | | | |'
    return f"| {s['n']} | {s['mean']:+.2f} | {s['t']:+.2f} | {s['win']*100:.0f}% | {s['pf']:.2f} | {s['total']:+.0f} | {s['mdd']:.0f} |"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data_dir'); ap.add_argument('out_dir')
    ap.add_argument('--cost-pips', type=float, default=0.7, help='round-trip cost per trade in pips')
    a = ap.parse_args()
    bars = load_bars(a.data_dir)
    if not bars:
        sys.exit('no bars loaded')
    t0, t1 = min(bars), max(bars)
    bdays = jp_business_days(t0.date() + timedelta(days=1), t1.date())
    tags = gotobi_set(bdays)
    trades = {'A': (7, 0, 9, 55, +1), 'A8': (8, 0, 9, 55, +1), 'B': (9, 55, 12, 0, -1)}
    rows = []
    for d in bdays:
        rec = {'date': d.isoformat(), 'tag': tags.get(d, 'ordinary'), 'weekday': d.strftime('%a')}
        ok = False
        for k, (h1, m1, h2, m2, sgn) in trades.items():
            p1 = price_at(bars, utc_of_jst(d, h1, m1)); p2 = price_at(bars, utc_of_jst(d, h2, m2))
            if p1 is None or p2 is None:
                rec[k] = ''
                continue
            rec[k] = round(sgn * (p2 - p1) / PIP, 2); ok = True
        if ok:
            rows.append(rec)
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, 'gotobi_trades.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['date', 'weekday', 'tag'] + list(trades)); w.writeheader(); w.writerows(rows)

    out = [f"# USD/JPY gotobi backtest\n\nData {t0:%Y-%m-%d} to {t1:%Y-%m-%d} UTC, {len(bars):,} one-minute bars, {len(rows)} JP business days.",
           f"Pips per trade. 'Net' deducts {a.cost_pips} pips round trip. Columns: trades, mean pips, t-stat, win rate, profit factor, total pips, max drawdown pips.\n"]
    hdr = '| Group | N | Mean | t | Win | PF | Total | MaxDD |\n|---|---|---|---|---|---|---|---|'
    labels = {'A': 'A: long 07:00 to 09:55 JST', 'A8': 'A8: long 08:00 to 09:55 JST', 'B': 'B: short 09:55 to 12:00 JST'}
    for k in trades:
        out.append(f"## {labels[k]}\n\n{hdr}")
        groups = {'gotobi (all)': lambda r: r['tag'] != 'ordinary', '  5/10/15/20/25 only': lambda r: r['tag'] == 'gotobi',
                  '  month-end only': lambda r: r['tag'] == 'month_end', 'ordinary days': lambda r: r['tag'] == 'ordinary'}
        for g, fn in groups.items():
            xs = [r[k] for r in rows if fn(r) and r[k] != '']
            out.append(f"| {g} gross " + fmt(stats(xs)))
            out.append(f"| {g} net " + fmt(stats([x - a.cost_pips for x in xs])))
        out.append('\nGotobi days by year (net):\n\n| Year | N | Mean | t | Win | PF | Total | MaxDD |\n|---|---|---|---|---|---|---|---|')
        by = defaultdict(list)
        for r in rows:
            if r['tag'] != 'ordinary' and r[k] != '':
                by[r['date'][:4]].append(r[k] - a.cost_pips)
        for y in sorted(by):
            out.append(f"| {y} " + fmt(stats(by[y])))
        for lo, hi in [('2015', '2020'), ('2021', '2026')]:
            xs = [r[k] - a.cost_pips for r in rows if r['tag'] != 'ordinary' and r[k] != '' and lo <= r['date'][:4] <= hi]
            out.append(f"| {lo}-{hi} " + fmt(stats(xs)))
        out.append('')
    with open(os.path.join(a.out_dir, 'gotobi_results.md'), 'w') as f:
        f.write('\n'.join(out))
    print('\n'.join(out))


if __name__ == '__main__':
    main()
