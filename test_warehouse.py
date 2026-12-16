import json
import unittest
from pathlib import Path
import duckdb


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect("taxi.duckdb", read_only=True)
        self.addCleanup(self.db.close)

    def test_grain(self):
        row = self.db.execute("""
            SELECT count(*), count(DISTINCT (service_date,pickup_hour,zone_id)),
                   sum(trips), sum(cents) FROM fact_pickups
        """).fetchone()
        self.assertEqual(row, (72756, 72756, 2859271, 5285141719))

    def test_export(self):
        r = json.loads(Path("report.json").read_text())
        self.assertEqual(sum(r["audit"].values()), 2964624)
        for k in ["hourly", "zones"]:
            self.assertEqual(sum(x[-2] if k=="zones" else x[3] for x in r[k]), r["audit"]["Accepted"])
            self.assertEqual(sum(x[-1] if k=="zones" else x[4] for x in r[k]), 5285141719)

    def test_calendar_and_peaks(self):
        peaks = self.db.execute("""
            SELECT weekend,pickup_hour,sum(trips),max(days)
            FROM hourly GROUP BY 1,2
            QUALIFY row_number() OVER(PARTITION BY weekend ORDER BY sum(trips) DESC)=1
            ORDER BY 1
        """).fetchall()
        self.assertEqual(peaks, [(False,18,159242,23),(True,16,48016,8)])
