-- One row per location, including TLC special codes.
CREATE TABLE dim_zone AS
SELECT LocationID::INTEGER AS zone_id, Borough AS borough,
       coalesce(Zone, 'Unspecified') AS zone_name
FROM read_csv_auto('zones.csv');
ALTER TABLE dim_zone ADD PRIMARY KEY(zone_id);

CREATE TABLE dim_date AS
SELECT d::DATE AS service_date, dayname(d) AS weekday,
       isodow(d) IN (6,7) AS weekend
FROM generate_series(DATE '2024-01-01', DATE '2024-01-31', INTERVAL 1 DAY) AS dates(d);

-- First matching rule wins. Retain an audit of all rows.
CREATE TEMP TABLE staged AS
SELECT tpep_pickup_datetime::DATE AS service_date,
       hour(tpep_pickup_datetime) AS pickup_hour, PULocationID AS zone_id,
       round(fare_amount * 100)::BIGINT AS fare_cents,
       CASE WHEN d.service_date IS NULL THEN 'Outside January or missing pickup'
            WHEN z.zone_id IS NULL OR PULocationID IN (264,265) THEN 'Unresolved pickup'
            WHEN tpep_dropoff_datetime IS NULL OR tpep_dropoff_datetime <= tpep_pickup_datetime THEN 'Invalid duration'
            WHEN NOT coalesce(trip_distance > 0,false) THEN 'Nonpositive or missing miles'
            WHEN NOT coalesce(fare_amount > 0,false) THEN 'Nonpositive or missing fare'
            ELSE 'Accepted' END AS status
FROM read_parquet('jan24.parquet') t
LEFT JOIN dim_date d ON d.service_date = tpep_pickup_datetime::DATE
LEFT JOIN dim_zone z ON z.zone_id = t.PULocationID;

CREATE TABLE audit AS SELECT status,count(*) AS trips FROM staged GROUP BY status;
-- Aggregate fact grain: date x hour x pickup zone.
CREATE TABLE fact_pickups AS
SELECT service_date,pickup_hour,zone_id,count(*) AS trips,sum(fare_cents)::BIGINT AS cents
FROM staged WHERE status='Accepted' GROUP BY ALL;

-- Include zero-volume days in each day-type denominator.
CREATE VIEW hourly AS
WITH totals AS (
  SELECT borough,weekend,pickup_hour,sum(trips) AS trips,sum(cents) AS cents
  FROM fact_pickups JOIN dim_zone USING(zone_id) JOIN dim_date USING(service_date)
  GROUP BY ALL
), days AS (SELECT weekend,count(*) AS days FROM dim_date GROUP BY weekend)
SELECT borough,weekend,pickup_hour,trips,cents,days,
       dense_rank() OVER(PARTITION BY borough,weekend ORDER BY trips DESC) AS hour_rank
FROM totals JOIN days USING(weekend);

CREATE VIEW zone_totals AS
SELECT zone_id,zone_name,borough,weekend,sum(trips) AS trips,sum(cents) AS cents
FROM fact_pickups JOIN dim_date USING(service_date) JOIN dim_zone USING(zone_id)
GROUP BY ALL;
