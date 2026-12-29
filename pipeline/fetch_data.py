#!/usr/bin/env python3
"""Fetch free public market data and write small JSON snapshots for the Trader Tools.

Standard library only. Runs on a schedule (GitHub Actions) so the browser never
needs CORS access to third-party hosts, and no API key is ever shipped to the
client. If a source fails, the previous snapshot is kept untouched.

Sources (all free, no key):
  - Economic calendar: ForexFactory weekly JSON feed (nfs.faireconomy.media)
  - Headlines: Investing.com public RSS feeds
  - Positioning: CFTC Commitments of Traders, Socrata API (publicreporting.cftc.gov)
  - Prices: Yahoo Finance chart endpoint (daily closes, used for correlations)
  - Fundamentals: SEC EDGAR company facts (data.sec.gov)
"""
import datetime as dt
import email.utils
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo
import xml.etree.ElementTree as ET

OUT = os.environ.get("TT_OUT", os.path.join(os.path.dirname(__file__), ".."))
UA = "Mozilla/5.0 (compatible; AzureCapitalTraderTools/2.0; +https://azurecapital.nl)"
SEC_UA = "AzureCapitalTraderTools/2.0 contact@azurecapital.nl"  # SEC asks for a contact in the UA


def get(url, ua=UA, timeout=25, retries=3):
    """GET with backoff on HTTP 429 (rate limit). Other errors raise immediately."""
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == retries:
                raise
            time.sleep(5 * (2 ** attempt))


def write(name, payload):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    print(f"wrote {name}")


def now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def safe(label, fn):
    try:
        return fn()
    except Exception as exc:  # keep going; one source must not break the rest
        print(f"[{label}] failed: {exc}", file=sys.stderr)
        return None


def read_previous(name):
    try:
        with open(os.path.join(OUT, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ---------------------------------------------------------------- calendar
def fetch_calendar():
    events = []
    for feed in ("ff_calendar_thisweek.json",):  # the free feed only publishes the current week
        try:
            rows = json.loads(get("https://nfs.faireconomy.media/" + feed))
        except Exception as exc:
            print(f"[calendar] {feed}: {exc}", file=sys.stderr)
            continue
        for r in rows:
            try:
                at = dt.datetime.fromisoformat(r["date"]).astimezone(dt.timezone.utc)
            except Exception:
                continue
            events.append({
                "id": f'{at.isoformat()}|{r.get("country")}|{r.get("title")}',
                "at": at.isoformat().replace("+00:00", "Z"),
                "currency": r.get("country") or "",
                "title": r.get("title") or "",
                "impact": (r.get("impact") or "Low").lower(),
                "forecast": r.get("forecast") or "",
                "previous": r.get("previous") or "",
                # The free weekly feed carries no actuals; kept if a source adds them.
                "actual": r.get("actual") or "",
            })
    if not events:
        raise RuntimeError("no events")
    seen, unique = set(), []
    for e in events:
        if e["id"] not in seen:
            seen.add(e["id"])
            unique.append(e)
    unique.sort(key=lambda e: e["at"])
    attached = fetch_fred_actuals(unique)
    print(f"[fred] actuals attached: {attached}")
    return {"generatedAt": now_iso(), "source": "ForexFactory weekly feed + FRED", "events": unique}


# ---------------------------------------------------------------- news
NEWS_FEEDS = {
    "forex": "https://www.investing.com/rss/news_1.rss",
    "stocks": "https://www.investing.com/rss/news_25.rss",
    "economy": "https://www.investing.com/rss/news_14.rss",
    "indicators": "https://www.investing.com/rss/news_95.rss",
}
INSTRUMENT_KEYWORDS = {
    "EURUSD": ["euro", "eur/usd", "ecb", "eurozone"],
    "GBPUSD": ["pound", "sterling", "gbp", "boe", "bank of england"],
    "USDJPY": ["yen", "jpy", "boj", "bank of japan", "japan"],
    "USDCHF": ["franc", "snb", "swiss"],
    "AUDUSD": ["aussie", "aud", "rba", "australia"],
    "USDCAD": ["loonie", "cad", "boc", "canada", "canadian"],
    "NZDUSD": ["kiwi", "nzd", "rbnz", "new zealand"],
    "XAUUSD": ["gold", "bullion"],
    "USOIL": ["oil", "crude", "opec", "brent", "wti"],
    "SPX500": ["s&p 500", "s&p500", "wall street", "stocks"],
    "NAS100": ["nasdaq", "tech stocks"],
    "BTCUSD": ["bitcoin", "btc", "crypto"],
    "USD": ["dollar", "fed", "federal reserve", "treasury", "usd", "powell"],
}


# Whole words only: "aud" must not match "Saudi", nor "cad" "decade", nor "oil" "turmoil".
INSTRUMENT_PATTERNS = {
    sym: re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(w) for w in words) + r")(?![a-z0-9])")
    for sym, words in INSTRUMENT_KEYWORDS.items()
}


def tag_instruments(text):
    low = text.lower()
    return [sym for sym, rx in INSTRUMENT_PATTERNS.items() if rx.search(low)]


def parse_pubdate(pub):
    """RSS dates: RFC 822 ("Tue, 29 Dec 2026 05:12:33 GMT") or Investing.com's "2026-12-29 05:12:33" (UTC).

    Returns None when the date cannot be read. An unreadable date is never replaced by "now":
    that would present old headlines as fresh news.
    """
    pub = (pub or "").strip()
    try:
        d = email.utils.parsedate_to_datetime(pub)
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(dt.timezone.utc)
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%b %d, %Y %H:%M GMT"):
        try:
            return dt.datetime.strptime(pub, fmt).replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    try:
        d = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)
    except ValueError:
        return None


def fetch_news():
    items, skipped = [], 0
    for topic, url in NEWS_FEEDS.items():
        try:
            root = ET.fromstring(get(url))
        except Exception as exc:
            print(f"[news] {topic}: {exc}", file=sys.stderr)
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            if not title or not link:
                continue
            when = parse_pubdate(pub)
            now = dt.datetime.now(dt.timezone.utc)
            if when is None or when > now + dt.timedelta(minutes=15):
                skipped += 1  # no reliable time, so it may not be shown as current
                continue
            when_iso = when.replace(microsecond=0).isoformat().replace("+00:00", "Z")
            desc = re.sub("<[^>]+>", "", it.findtext("description") or "").strip()
            items.append({
                "title": title,
                "link": link,
                "at": when_iso,
                "topic": topic,
                "source": "Investing.com",
                "summary": desc[:280],
                "instruments": tag_instruments(title + " " + desc),
            })
    if skipped:
        print(f"[news] skipped without a readable date: {skipped}", file=sys.stderr)
    if not items:
        raise RuntimeError("no headlines")
    items.sort(key=lambda i: i["at"], reverse=True)
    seen, unique = set(), []
    for i in items:
        if i["link"] not in seen:
            seen.add(i["link"])
            unique.append(i)
    return {"generatedAt": now_iso(), "items": unique[:200]}


# ---------------------------------------------------------------- COT
COT_MARKETS = {
    "EUR": "EURO FX - CHICAGO MERCANTILE EXCHANGE",
    "GBP": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE",
    "JPY": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE",
    "CHF": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE",
    "CAD": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "AUD": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "NZD": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "GOLD": "GOLD - COMMODITY EXCHANGE INC.",
    "SP500": "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
    "NASDAQ": "NASDAQ-100 Consolidated - CHICAGO MERCANTILE EXCHANGE",
    "CRUDE": "WTI-PHYSICAL - NEW YORK MERCANTILE EXCHANGE",
    "BITCOIN": "BITCOIN - CHICAGO MERCANTILE EXCHANGE",
}


def fetch_cot():
    base = "https://publicreporting.cftc.gov/resource/jun7-fc8e.json"
    out = {}
    previous = read_previous("cot.json").get("markets", {})  # each series carries its own report date
    for key, market in COT_MARKETS.items():
        where = f"market_and_exchange_names='{market}' AND futonly_or_combined='Combined'"
        qs = urllib.parse.urlencode({"$where": where, "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": 60})
        try:
            rows = json.loads(get(base + "?" + qs))
        except Exception as exc:
            print(f"[cot] {key}: {exc}", file=sys.stderr)
            continue
        series = []
        for r in rows:
            try:
                nl = int(float(r["noncomm_positions_long_all"]))
                ns = int(float(r["noncomm_positions_short_all"]))
                cl = int(float(r["comm_positions_long_all"]))
                cs = int(float(r["comm_positions_short_all"]))
                oi = int(float(r["open_interest_all"]))
            except (KeyError, ValueError, TypeError):
                continue
            series.append({
                "date": r["report_date_as_yyyy_mm_dd"][:10],
                "specLong": nl, "specShort": ns, "specNet": nl - ns,
                "commLong": cl, "commShort": cs, "commNet": cl - cs,
                "openInterest": oi,
            })
        if series:
            series.sort(key=lambda s: s["date"])
            out[key] = {"market": market, "series": series}
    if not out:
        raise RuntimeError("no COT markets")
    for key in COT_MARKETS:
        if key not in out and key in previous:
            out[key] = previous[key]
    return {"generatedAt": now_iso(), "source": "CFTC Commitments of Traders (futures and options, combined)", "markets": out}


# ---------------------------------------------------------------- prices
PRICE_SYMBOLS = {
    "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X", "USDCHF": "USDCHF=X",
    "USDCAD": "USDCAD=X", "AUDUSD": "AUDUSD=X", "NZDUSD": "NZDUSD=X",
    "XAUUSD": "GC=F", "SPX500": "ES=F", "NAS100": "NQ=F", "USOIL": "CL=F", "BTCUSD": "BTC-USD",
}


def daily_bars(ts, closes, meta, now):
    """Completed daily closes as [local trading date, close].

    Yahoo stamps a bar with the start of the exchange's local day. Reading that in UTC moves FX bars
    one day back in summer time, which misaligns them with futures. The running day is not a close yet,
    so it is left out.
    """
    try:
        tz = zoneinfo.ZoneInfo(meta.get("exchangeTimezoneName") or "UTC")
    except Exception:
        tz = dt.timezone.utc
    today = now.astimezone(tz).date()
    by_day = {}
    for t, c in zip(ts, closes):
        if c is None or c <= 0:
            continue
        day = dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(tz).date()
        if day < today:
            by_day[day.isoformat()] = round(c, 6)
    return [[d, by_day[d]] for d in sorted(by_day)]


def fetch_prices():
    out, fetched = {}, {}
    old = read_previous("prices.json")  # keep the last series for any symbol that fails this run
    previous, old_fetched = old.get("series", {}), old.get("fetchedAt", {})
    for name, sym in PRICE_SYMBOLS.items():
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym)
               + "?range=1y&interval=1d")
        time.sleep(1.5)  # space out requests to stay under Yahoo's burst limit
        try:
            j = json.loads(get(url))
            res = j["chart"]["result"][0]
            ts = res["timestamp"]
            closes = res["indicators"]["quote"][0]["close"]
        except Exception as exc:
            print(f"[prices] {name}: {exc}", file=sys.stderr)
            continue
        bars = daily_bars(ts, closes, res.get("meta", {}), dt.datetime.now(dt.timezone.utc))
        if bars:
            out[name] = bars
            fetched[name] = now_iso()
    for name in PRICE_SYMBOLS:
        if name not in out and name in previous:
            out[name] = previous[name]
            fetched[name] = old_fetched.get(name) or old.get("generatedAt")
    if not any(v and v != old_fetched.get(k) and v != old.get("generatedAt") for k, v in fetched.items()):
        raise RuntimeError("no prices")  # nothing new: keep the previous file and its timestamp
    return {"generatedAt": now_iso(), "source": "Yahoo Finance daily closes", "fetchedAt": fetched, "series": out}


# ---------------------------------------------------------------- fundamentals
WATCHLIST = {  # ticker: (SEC CIK, name)
    "AAPL": ("0000320193", "Apple"), "MSFT": ("0000789019", "Microsoft"),
    "GOOGL": ("0001652044", "Alphabet"), "AMZN": ("0001018724", "Amazon"),
    "META": ("0001326801", "Meta Platforms"), "NVDA": ("0001045810", "NVIDIA"),
    "TSLA": ("0001318605", "Tesla"), "JPM": ("0000019617", "JPMorgan Chase"),
    "NFLX": ("0001065280", "Netflix"), "WMT": ("0000104169", "Walmart"),
    "KO": ("0000021344", "Coca-Cola"), "NKE": ("0000320187", "Nike"),
}
CONCEPTS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "grossProfit": ["GrossProfit"],
    "operatingIncome": ["OperatingIncomeLoss"],
    "netIncome": ["NetIncomeLoss"],
    "operatingCashFlow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
}


def annual_values(facts, concept_names):
    """Full-year values keyed by the calendar year in which the fiscal year ENDS.

    In EDGAR company facts "fy" is the year of the filing, not of the figure: every 10-K repeats two or
    three earlier years under the same "fy". The period itself (start/end) is therefore used. For a
    period reported more than once the latest filing wins (restatements). Later concepts only fill years
    that the preferred concept does not cover.
    """
    out = {}
    for concept in concept_names:
        node = facts.get("us-gaap", {}).get(concept)
        if not node:
            continue
        best = {}
        for f in node.get("units", {}).get("USD", []):
            if f.get("form") not in ("10-K", "10-K/A") or not f.get("start") or not f.get("end"):
                continue
            start, end = dt.date.fromisoformat(f["start"]), dt.date.fromisoformat(f["end"])
            if not 340 <= (end - start).days <= 380:
                continue  # quarters and cumulative periods
            # 52/53-week years can end in the first days of January
            year = end.year - 1 if (end.month == 1 and end.day <= 7) else end.year
            prev = best.get(year)
            if prev is None or (f["end"], f.get("filed", "")) > (prev["end"], prev.get("filed", "")):
                best[year] = f
        for year, f in best.items():
            out.setdefault(str(year), {"val": f["val"], "end": f["end"]})
    return out


def fetch_fundamentals():
    out = {}
    for ticker, (cik, name) in WATCHLIST.items():
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        try:
            data = json.loads(get(url, ua=SEC_UA))
        except Exception as exc:
            print(f"[fundamentals] {ticker}: {exc}", file=sys.stderr)
            continue
        facts = data.get("facts", {})
        series = {k: annual_values(facts, v) for k, v in CONCEPTS.items()}
        years = sorted({y for s in series.values() for y in s}, key=int)[-5:]
        rows = {}

        def val(kind, year):
            return (series[kind].get(year) or {}).get("val")

        for y in years:
            rev = val("revenue", y)
            ocf = val("operatingCashFlow", y)
            capex = val("capex", y)
            rows[y] = {
                "revenue": rev,
                "periodEnd": next((s[y]["end"] for s in series.values() if y in s), None),
                "grossProfit": val("grossProfit", y),
                "operatingIncome": val("operatingIncome", y),
                "netIncome": val("netIncome", y),
                "operatingCashFlow": ocf,
                "capex": capex,
                "freeCashFlow": (ocf - abs(capex)) if (ocf is not None and capex is not None) else None,
            }
        out[ticker] = {"name": name, "cik": cik, "entityName": data.get("entityName"), "annual": rows}
    if not out:
        raise RuntimeError("no fundamentals")
    previous = read_previous("fundamentals.json")
    if previous.get("schema") == 2:
        for ticker in WATCHLIST:
            if ticker not in out and ticker in previous.get("companies", {}):
                out[ticker] = previous["companies"][ticker]
    return {
        "generatedAt": now_iso(),
        "source": "SEC EDGAR company facts (10-K annual filings)",
        "schema": 2,  # years are period years (fiscal year end), not filing years
        "note": "Annual figures only, by the calendar year in which the fiscal year ends. Latest quarter is not included.",
        "companies": out,
    }



# ---------------------------------------------------------------- FRED actuals (official US releases)
# Needs FRED_API_KEY (free key from fred.stlouisfed.org). Without it the calendar keeps forecasts only.
FRED_MAP = [
    # (calendar title, FRED series, release id, transform)
    ("CPI m/m", "CPIAUCSL", 10, "pct"),
    ("Core CPI m/m", "CPILFESL", 10, "pct"),
    ("Core PCE Price Index m/m", "PCEPILFE", 54, "pct"),
    ("Non-Farm Employment Change", "PAYEMS", 50, "diff"),
    ("Unemployment Rate", "UNRATE", 50, "level"),
    ("Average Hourly Earnings m/m", "CES0500000003", 50, "pct"),
    ("Retail Sales m/m", "RSAFS", 9, "pct"),
]


def fred(path, **params):
    key = os.environ.get("FRED_API_KEY", "")
    if not key:
        raise RuntimeError("FRED_API_KEY not set")
    q = urllib.parse.urlencode(dict(params, api_key=key, file_type="json"))
    return json.loads(get("https://api.stlouisfed.org/fred/" + path + "?" + q))


def fmt_actual(value, transform):
    if transform == "pct":
        return f"{value:.1f}%"
    if transform == "level":
        return f"{value:.1f}%"
    return f"{value:+,.0f}K"


def fetch_fred_actuals(events):
    """Attach official actuals to past calendar events whose title maps to a FRED series.

    Observation dates are the first day of the reference month. These releases report the
    month before the event. If that month is missing, no actual is shown.
    Events in the future never get an actual.
    """
    if not os.environ.get("FRED_API_KEY"):
        print("[fred] FRED_API_KEY not set, skipping actuals", file=sys.stderr)
        return 0
    now = dt.datetime.now(dt.timezone.utc)
    transforms = {title: tr for title, _, _, tr in FRED_MAP}
    series_by_title = {}
    for title, series_id, _, transform in FRED_MAP:
        try:
            obs = fred("series/observations", series_id=series_id, sort_order="asc")["observations"]
        except Exception as exc:
            print(f"[fred] {series_id}: {exc}", file=sys.stderr)
            continue
        vals = [(o["date"], float(o["value"])) for o in obs if o["value"] not in (".", "")]
        out = []
        for i in range(1, len(vals)):
            od, v = vals[i]
            pd, pv = vals[i - 1]
            gap = (int(od[:4]) - int(pd[:4])) * 12 + int(od[5:7]) - int(pd[5:7])
            if gap != 1 and transform != "level":
                continue  # a missing month would turn a two-month change into a monthly one
            if transform == "pct":
                if not pv:
                    continue
                out.append((od, (v / pv - 1) * 100))
            elif transform == "diff":
                out.append((od, v - pv))
            else:
                out.append((od, v))
        series_by_title[title] = out

    attached = 0
    for e in events:
        # FRED covers US releases only, so only USD events may take a FRED actual.
        if e.get("actual") or e.get("currency") != "USD" or e["title"] not in series_by_title:
            continue
        when = dt.datetime.fromisoformat(e["at"].replace("Z", "+00:00"))
        if when > now:
            continue
        # These releases report the month before the release. If that month is not in FRED yet,
        # there is no actual; the older month would be wrong.
        first = when.date().replace(day=1)
        month = (first - dt.timedelta(days=1)).replace(day=1).isoformat()
        value = dict(series_by_title[e["title"]]).get(month)
        if value is None:
            continue
        e["actual"] = fmt_actual(value, transforms[e["title"]])
        attached += 1
    return attached


# ---------------------------------------------------------------- main
def main():
    jobs = {
        "calendar.json": fetch_calendar,
        "news.json": fetch_news,
        "cot.json": fetch_cot,
        "prices.json": fetch_prices,
        "fundamentals.json": fetch_fundamentals,
    }
    status = {}
    for name, fn in jobs.items():
        result = safe(name, fn)
        if result is None:
            status[name] = "kept previous snapshot"  # the file keeps its own older generatedAt
            continue
        write(name, result)
        status[name] = "updated"
    write("meta.json", {"generatedAt": now_iso(), "status": status})


if __name__ == "__main__":
    main()
