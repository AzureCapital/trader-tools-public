"""Regressietests voor de datapipeline. Draaien: python3 -m unittest discover -s tests"""
import datetime as dt, json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
import fetch_data as fd

UTC = dt.timezone.utc


def fact(start, end, val, fy, filed, form="10-K"):
    return {"start": start, "end": end, "val": val, "fy": fy, "fp": "FY", "form": form, "filed": filed}


class Fundamentals(unittest.TestCase):
    def facts(self, rows, concept="Revenues"):
        return {"us-gaap": {concept: {"units": {"USD": rows}}}}

    def test_year_is_period_not_filing(self):
        # Eén 10-K over 2024 herhaalt 2022 en 2023, allemaal met fy=2024.
        f = self.facts([fact("2021-10-01", "2022-09-30", 1, 2024, "2024-11-01"), fact("2022-10-01", "2023-09-30", 2, 2024, "2024-11-01"), fact("2023-10-01", "2024-09-30", 3, 2024, "2024-11-01")])
        self.assertEqual({y: v["val"] for y, v in fd.annual_values(f, ["Revenues"]).items()}, {"2022": 1, "2023": 2, "2024": 3})

    def test_restatement_quarters_and_53_weeks(self):
        f = self.facts([fact("2023-01-01", "2023-12-31", 5, 2023, "2024-02-01"), fact("2023-01-01", "2023-12-31", 6, 2024, "2025-02-01"), fact("2023-10-01", "2023-12-31", 99, 2023, "2024-02-01"), fact("2024-01-01", "2025-01-03", 7, 2024, "2025-02-20")])
        self.assertEqual({y: v["val"] for y, v in fd.annual_values(f, ["Revenues"]).items()}, {"2023": 6, "2024": 7})

    def test_later_concept_fills_gaps_only(self):
        f = self.facts([fact("2019-01-01", "2019-12-31", 1, 2019, "2020-02-01"), fact("2020-01-01", "2020-12-31", 2, 2020, "2021-02-01")], "SalesRevenueNet")
        f["us-gaap"]["Revenues"] = {"units": {"USD": [fact("2020-01-01", "2020-12-31", 20, 2020, "2021-02-01")]}}
        self.assertEqual({y: v["val"] for y, v in fd.annual_values(f, ["Revenues", "SalesRevenueNet"]).items()}, {"2020": 20, "2019": 1})


class Prices(unittest.TestCase):
    def test_summer_time_day_and_running_bar(self):
        tz = "Europe/London"
        # Yahoo: 00:00 Londen = 23:00 UTC de dag ervoor
        ts = [int(dt.datetime(2026, 7, 6, 23, tzinfo=UTC).timestamp()), int(dt.datetime(2026, 7, 7, 23, tzinfo=UTC).timestamp())]
        bars = fd.daily_bars(ts, [1.1, 1.2], {"exchangeTimezoneName": tz}, dt.datetime(2026, 7, 8, 12, tzinfo=UTC))
        self.assertEqual(bars, [["2026-07-07", 1.1]])  # juiste dag; lopende dag (8 juli) niet als slotkoers

    def test_failed_symbol_keeps_old_timestamp(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(fd, "OUT", d), mock.patch.object(fd.time, "sleep"):
            json.dump({"generatedAt": "2026-01-01T00:00:00Z", "series": {"EURUSD": [["2025-12-31", 1.0]]}}, open(os.path.join(d, "prices.json"), "w"))

            def get(url, **k):
                if "EURUSD" in url:
                    raise RuntimeError("down")
                return json.dumps({"chart": {"result": [{"timestamp": [1767225600], "meta": {}, "indicators": {"quote": [{"close": [5.0]}]}}]}}).encode()
            with mock.patch.object(fd, "get", get):
                out = fd.fetch_prices()
            self.assertEqual(out["fetchedAt"]["EURUSD"], "2026-01-01T00:00:00Z")
            with mock.patch.object(fd, "get", side_effect=RuntimeError("down")):
                with self.assertRaises(RuntimeError):
                    fd.fetch_prices()


class News(unittest.TestCase):
    def test_dates(self):
        want = dt.datetime(2026, 12, 29, 5, 12, 33, tzinfo=UTC)
        for s in ("2026-12-29 05:12:33", "Tue, 29 Dec 2026 05:12:33 GMT", "Tue, 29 Dec 2026 00:12:33 -0500", "2026-12-29T05:12:33Z"):
            self.assertEqual(fd.parse_pubdate(s), want, s)
        self.assertIsNone(fd.parse_pubdate("gisteren")); self.assertIsNone(fd.parse_pubdate(""))

    def test_unreadable_date_is_not_shown_as_now(self):
        rss = b"<rss><channel><item><title>Oud</title><link>https://x/1</link><pubDate>???</pubDate></item><item><title>Goed</title><link>https://x/2</link><pubDate>2026-12-01 10:00:00</pubDate></item></channel></rss>"
        with mock.patch.object(fd, "get", return_value=rss):
            items = fd.fetch_news()["items"]
        self.assertEqual([(i["title"], i["at"]) for i in items], [("Goed", "2026-12-01T10:00:00Z")])

    def test_whole_words(self):
        self.assertEqual(fd.tag_instruments("Saudi decade of turmoil and federal compound fraud"), [])
        self.assertEqual(fd.tag_instruments("Gold steady as Fed holds; EUR/USD flat"), ["EURUSD", "XAUUSD", "USD"])


class Fred(unittest.TestCase):
    def run_it(self, obs, at="2026-12-10T13:30:00Z"):
        ev = [{"title": "CPI m/m", "currency": "USD", "at": at, "actual": ""}]
        with mock.patch.dict(os.environ, {"FRED_API_KEY": "x"}), mock.patch.object(fd, "fred", return_value={"observations": obs}):
            fd.fetch_fred_actuals(ev)
        return ev[0]["actual"]

    def test_only_the_reported_month(self):
        o = [{"date": "2026-09-01", "value": "100"}, {"date": "2026-10-01", "value": "101"}]
        self.assertEqual(self.run_it(o), "")  # november nog niet binnen: geen oktober tonen
        self.assertEqual(self.run_it(o + [{"date": "2026-11-01", "value": "101.202"}]), "0.2%")

    def test_gap_is_no_monthly_change(self):
        self.assertEqual(self.run_it([{"date": "2026-09-01", "value": "100"}, {"date": "2026-10-01", "value": "."}, {"date": "2026-11-01", "value": "103"}]), "")


if __name__ == "__main__":
    unittest.main()
