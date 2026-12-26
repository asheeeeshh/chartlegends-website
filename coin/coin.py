"""The Coin vs. Wall Street: flips the coin and keeps the score. Standard library only.

python3 coin/coin.py    updates log.json from schedule.json. Safe to run at any time, as often as you like.

Rules
- The flip is the first number the NIST Randomness Beacon publishes at or after 9:00 AM New York time on flip day.
  Last hex digit even = heads, odd = tails.
- If NIST publishes nothing from 9:00 to 9:29, the flip is the drand "quicknet" round of 9:30 AM, read the same way.
- The coin buys at that day's opening price and sells at the opening price of the next flip day.
  The last flip sells at the close on December 31. Wall Street is SPY, bought once and held.
- Dividends count for both sides. No fees or taxes for either side.
- If a stock can't be priced at both ends of a week, the coin holds SPY that week.
"""
import datetime as dt, json, pathlib, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

NY, HERE = ZoneInfo("America/New_York"), pathlib.Path(__file__).parent
QUICKNET, GENESIS, PERIOD = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971", 1692803367, 3


def get(url):
    """JSON from a URL. None if the server says there is nothing there; any other failure raises, so it can't pass for a missing number."""
    for wait in (0, 3, 10, 30):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except OSError as e:
            err = e
    raise RuntimeError(f"{url}: {err}")


def side(number):
    return "heads" if int(number[-1], 16) % 2 == 0 else "tails"


def flip(day, now=None):
    """The public random number for a flip day and what it means. None if it isn't out yet."""
    nine = dt.datetime.combine(dt.date.fromisoformat(day), dt.time(9), NY)
    now = now or dt.datetime.now(NY)
    if now < nine:
        return None
    got = get(f"https://beacon.nist.gov/beacon/2.0/pulse/time/next/{int(nine.timestamp() * 1000) - 1}")
    if got:
        p = got["pulse"]
        at = dt.datetime.fromisoformat(p["timeStamp"].replace("Z", "+00:00"))
        if at < nine:
            raise RuntimeError(f"NIST answered with an earlier number: {at}")
        if at < nine + dt.timedelta(minutes=30):
            return record("NIST Randomness Beacon", at, p["outputValue"], p["uri"])
    if now < nine + dt.timedelta(minutes=31):
        return None
    at = nine + dt.timedelta(minutes=30)
    link = f"https://api.drand.sh/{QUICKNET}/public/{-(-(int(at.timestamp()) - GENESIS) // PERIOD) + 1}"
    return record("drand quicknet", at, get(link)["randomness"], link)


def record(source, at, number, link):
    return {"side": side(number), "source": source, "time": at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "number": number, "link": link}


_cache = {}


def prices(ticker):
    """{day: (open, close)} and {ex-dividend day: amount}, finished trading days only."""
    if ticker not in _cache:
        r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=2y&interval=1d&events=div")["chart"]["result"][0]
        date = lambda s: dt.datetime.fromtimestamp(s, NY).date().isoformat()
        q, now = r["indicators"]["quote"][0], dt.datetime.now(NY)
        bars = {date(t): (o, c) for t, o, c in zip(r["timestamp"], q["open"], q["close"]) if o and c}
        if now.time() < dt.time(16, 20):
            bars.pop(now.date().isoformat(), None)
        divs = {date(int(k)): v["amount"] for k, v in r.get("events", {}).get("dividends", {}).items()}
        _cache[ticker] = bars, divs
    return _cache[ticker]


def growth(ticker, buy, sell, at_close=False):
    """Buy at the open of one day, sell at the open (or close) of another, dividends included. None if a price is missing."""
    bars, divs = prices(ticker)
    if buy not in bars or sell not in bars:
        return None
    a, b = bars[buy][0], bars[sell][1 if at_close else 0]
    d = sum(v for k, v in divs.items() if buy < k <= sell)
    return {"buy": round(a, 4), "sell": round(b, 4), "dividends": round(d, 4), "growth": (b + d) / a}


def trading_day(day):
    """The first finished trading day on or after a date."""
    return next((d for d in sorted(prices("SPY")[0]) if d >= day), None)


def update(plan, log, today=None, flip=flip):
    """Adds what is missing. Never rewrites a flip or a finished week."""
    rows, today = log["flips"], today or dt.datetime.now(NY).date().isoformat()
    for n, s in enumerate(plan["flips"]):
        if s["date"] > today:
            break
        if n == len(rows):
            f = flip(s["date"])
            if not f:
                break
            rows.append({**s, "result": f, "pick": s[f["side"]], "ticker": s[f["side"] + "Ticker"]})
    coin = wall = plan["start"]
    log["live"] = None
    for n, r in enumerate(rows):
        if "done" in r:
            coin, wall = r["done"]["coin"], r["done"]["wall"]
            continue
        last = n == len(plan["flips"]) - 1
        buy = trading_day(r["date"])
        if not buy:
            break
        end = trading_day(plan["lastDay"] if last else plan["flips"][n + 1]["date"])
        sell = end or max(prices("SPY")[0])
        at_close = last or not end
        w, c = growth("SPY", buy, sell, at_close), growth(r["ticker"], buy, sell, at_close)
        now = {"from": buy, "to": sell, "stock": c or w, "spy": w}
        if not c:
            now["note"] = f"{r['pick']} could not be priced, so the coin held SPY"
        now |= {"coin": round(coin * now["stock"]["growth"], 2), "wall": round(wall * w["growth"], 2)}
        if not end:
            log["live"] = {"asOf": sell, "coin": now["coin"], "wall": now["wall"]}
            break
        r["done"] = now
        coin, wall = now["coin"], now["wall"]
    log["official"] = {"coin": coin, "wall": wall, "weeks": sum("done" in r for r in rows)}
    return log


if __name__ == "__main__":
    plan, path = json.loads((HERE / "schedule.json").read_text()), HERE / "log.json"
    old = path.read_text() if path.exists() else '{"flips": []}'
    new = json.dumps(update(plan, json.loads(old)), indent=1, ensure_ascii=False) + "\n"
    if new != old:
        path.write_text(new)
    print("log.json updated" if new != old else "nothing new")
