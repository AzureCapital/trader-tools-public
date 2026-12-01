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
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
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


def tag_instruments(text):
    low = text.lower()
    return [sym for sym, words in INSTRUMENT_KEYWORDS.items() if any(w in low for w in words)]


def fetch_news():
    items = []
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
            try:
                when = dt.datetime.strptime(pub[:25], "%a, %d %b %Y %H:%M:%S").replace(tzinfo=dt.timezone.utc)
                when_iso = when.isoformat().replace("+00:00", "Z")
            except Exception:
                when_iso = now_iso()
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
    "CRUDE": "CRUDE OIL, LIGHT SWEET-WTI - ICE FUTURES U.S.",
    "BITCOIN": "BITCOIN - CHICAGO MERCANTILE EXCHANGE",
}


def fetch_cot():
    base = "https://publicreporting.cftc.gov/resource/jun7-fc8e.json"
    out = {}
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
    return {"generatedAt": now_iso(), "source": "CFTC Commitments of Traders (futures and options, combined)", "markets": out}


# ---------------------------------------------------------------- prices
PRICE_SYMBOLS = {
    "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X", "USDCHF": "USDCHF=X",
    "USDCAD": "USDCAD=X", "AUDUSD": "AUDUSD=X", "NZDUSD": "NZDUSD=X",
    "XAUUSD": "GC=F", "SPX500": "ES=F", "NAS100": "NQ=F", "USOIL": "CL=F", "BTCUSD": "BTC-USD",
}


def fetch_prices():
    out = {}
    previous = {}
    try:  # keep yesterday's series for any symbol that fails this run
        with open(os.path.join(OUT, "prices.json"), encoding="utf-8") as f:
            previous = json.load(f).get("series", {})
    except Exception:
        pass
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
        bars = []
        for t, c in zip(ts, closes):
            if c is None:
                continue
            bars.append([dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(), round(c, 6)])
        if bars:
            out[name] = bars
    for name in PRICE_SYMBOLS:
        if name not in out and name in previous:
            out[name] = previous[name]
    if not out:
        raise RuntimeError("no prices")
    return {"generatedAt": now_iso(), "source": "Yahoo Finance daily closes", "series": out}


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
    for concept in concept_names:
        node = facts.get("us-gaap", {}).get(concept)
        if not node:
            continue
        units = node.get("units", {}).get("USD", [])
        by_year = {}
        for f in units:
            if f.get("form") not in ("10-K", "10-K/A") or f.get("fp") != "FY":
                continue
            fy = f.get("fy")
            if fy is None:
                continue
            prev = by_year.get(fy)
            if prev is None or f.get("filed", "") > prev.get("filed", ""):
                by_year[fy] = f
        if by_year:
            return {str(y): v["val"] for y, v in by_year.items()}
    return {}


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
        for y in years:
            rev = series["revenue"].get(y)
            ocf = series["operatingCashFlow"].get(y)
            capex = series["capex"].get(y)
            rows[y] = {
                "revenue": rev,
                "grossProfit": series["grossProfit"].get(y),
                "operatingIncome": series["operatingIncome"].get(y),
                "netIncome": series["netIncome"].get(y),
                "operatingCashFlow": ocf,
                "capex": capex,
                "freeCashFlow": (ocf - abs(capex)) if (ocf is not None and capex is not None) else None,
            }
        out[ticker] = {"name": name, "cik": cik, "entityName": data.get("entityName"), "annual": rows}
    if not out:
        raise RuntimeError("no fundamentals")
    return {
        "generatedAt": now_iso(),
        "source": "SEC EDGAR company facts (10-K annual filings)",
        "note": "Annual figures only. Latest quarter is not included.",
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

    Observation dates are the first day of the reference month. A release for month M
    comes out after M ends, so the latest observation dated on or before the event day
    is the period that event reports. Events in the future never get an actual.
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
            pv = vals[i - 1][1]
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
        day = when.date().isoformat()
        match = [(od, v) for od, v in series_by_title[e["title"]] if od <= day]
        if not match:
            continue
        od, value = match[-1]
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
            status[name] = "kept previous snapshot"
            continue
        write(name, result)
        status[name] = "updated"
    write("meta.json", {"generatedAt": now_iso(), "status": status})


if __name__ == "__main__":
    main()
