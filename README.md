# NYC taxi warehouse | Pickup patterns

**[Open the dashboard](https://andreokhoury.github.io/cloud-warehouse/)** · [Cloud runs](https://github.com/andreokhoury/cloud-warehouse/actions) · [SQL model](warehouse.sql) · [Python build](build.py) · [Tests](test_warehouse.py)

When should an operations analyst investigate pickup coverage? In January 2024 the busiest yellow taxi pickup hour across included areas began at **6 pm on weekdays** (6,924 pickups per weekday, rounded) and **4 pm on weekends** (6,002 per weekend day). Compare Manhattan with Queens in the dashboard. Queens peaked at 4 pm for both day types.

Treat these windows as candidates for a coverage study. Recorded trips tell us where pickups occurred. To evaluate staffing, add available vehicles, wait times and unserved requests. A single month cannot establish seasonality.

## Architecture

NYC TLC Parquet + zone CSV → Python checksum validation → DuckDB SQL → dimensional warehouse → JSON summaries → GitHub Pages

GitHub Actions provisions an ephemeral Linux runner on pushes to main or manual runs. It rebuilds the historical snapshot, tests the database, checks that report.json matches the committed dashboard data and retains a downloadable database artifact for seven days. The workflow has read-only repository permissions. GitHub Pages independently serves the committed snapshot. A failed validation does not roll back a Pages deployment.

This is a cloud batch warehouse built with embedded DuckDB. It has no continuously running database service. The dashboard queries compact aggregates in the browser. A production extension would partition by month, validate late corrections and promote only passing versions.

| Relation | Grain and purpose |
| --- | --- |
| dim_date | One calendar date, including holidays in the weekday count |
| dim_zone | One TLC location ID |
| fact_pickups | 72,756 combinations of local pickup date, hour and zone with trips and base fare cents |
| hourly | Area, day type and pickup hour with a within-area rank |
| zone_totals | Pickup zone and day type for weighted totals |
| audit | One count per mutually exclusive validation outcome |

## Reconciliation

Of 2,964,624 source records, 2,859,271 met the analysis rules. Their base fares totaled $52,851,417.19. Mean fare is total cents divided by trips and then by 100. Base fares exclude tips and extras and do not measure profit.

| First exclusion | Rows |
| --- | ---: |
| Outside January or missing pickup | 18 |
| Unmatched or special pickup code 264 or 265 | 12,018 |
| Missing or nonpositive duration | 717 |
| Missing or nonpositive distance | 58,152 |
| Missing or nonpositive fare | 34,448 |

These are scope exclusions. Some rows may be legitimate adjustments. Every source row counts once. The source lacks a reliable unique trip key, so identical-looking trips are retained. No imputation or upper trimming. The TLC cautions that submitted records can contain inaccuracies.

## Reproduce with Python 3.11

~~~sh
python -m pip install duckdb==1.4.3
python build.py
python -m unittest -v
python -m http.server 8000 --bind 127.0.0.1
~~~

Visit http://127.0.0.1:8000/. For offline input use python build.py PATH with jan24.parquet and zones.csv in that directory. A changed source fingerprint stops ingestion for review. Query taxi.duckdb with DuckDB after building or extracting a successful run artifact.

~~~sql
SELECT borough, weekend, pickup_hour, round(trips / days, 1) AS pickups_per_day
FROM hourly WHERE hour_rank = 1
ORDER BY borough, weekend, pickup_hour;
~~~

## Data and credit

New York City Taxi and Limousine Commission, [TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). [January 2024 yellow taxi Parquet](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet) and [taxi zone lookup](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv). Field definitions follow the [yellow taxi dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf). This independent AI-assisted portfolio study filters and aggregates the source. No City endorsement is implied.
