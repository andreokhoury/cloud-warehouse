"""Build an aggregate DuckDB snapshot and a compact dashboard export."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

import duckdb

BASE = "https://d37ci6vzurychx.cloudfront.net/"
INPUTS = {
    "jan24.parquet": ("trip-data/yellow_tripdata_2024-01.parquet",
                      "c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510"),
    "zones.csv": ("misc/taxi_zone_lookup.csv",
                  "1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed")
}


def build(source=None):
    root = Path.cwd()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        try:
            os.chdir(tmp)
            for name, (url, expected) in INPUTS.items():
                if source:
                    shutil.copyfile(source / name, name)
                else:
                    urllib.request.urlretrieve(BASE + url, name)
                with open(name, "rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                        raise ValueError("Source changed, review before accepting " + name)
            with duckdb.connect("taxi.duckdb") as db:
                db.execute("SET threads=2")
                db.execute((root / "warehouse.sql").read_text())
                q = lambda sql: db.execute(sql).fetchall()
                audit = dict(q("SELECT * FROM audit ORDER BY status"))
                assert sum(audit.values()) == q("SELECT count(*) FROM 'jan24.parquet'")[0][0]
                totals = q("SELECT count(*),sum(fare_cents) FROM staged WHERE status='Accepted'")
                for table in ["fact_pickups", "hourly", "zone_totals"]:
                    assert q(f"SELECT sum(trips),sum(cents) FROM {table}") == totals
                assert q("SELECT count(*) FROM dim_date") == [(31,)]
                result = dict(audit=audit, hourly=q("SELECT * FROM hourly ORDER BY 1,2,3"),
                              zones=q("SELECT * FROM zone_totals ORDER BY 1,4"))
            Path("report.json").write_text(json.dumps(result, separators=(",", ":")))
            print(audit, totals)
            for name in ["taxi.duckdb", "report.json"]:
                os.replace(name, root / name)
        finally:
            os.chdir(root)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
