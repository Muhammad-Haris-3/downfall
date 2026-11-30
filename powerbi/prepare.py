"""Build the small CSVs the Power BI dashboard reads. Run from the repo root:
    python powerbi/prepare.py
"""
import json
import duckdb

OUT = "powerbi/data"
con = duckdb.connect()
con.sql("SET TimeZone = 'America/New_York'")

stations = json.load(open("data/stations.json", encoding="utf8"))
con.execute("CREATE TABLE st (id VARCHAR, short VARCHAR, name VARCHAR, cap INT, lat DOUBLE, lon DOUBLE)")
con.executemany("INSERT INTO st VALUES (?,?,?,?,?,?)",
                [(k, v["short"], v["name"], v["cap"], v["lat"], v["lon"]) for k, v in stations.items()])

TRIPS = "'data/marts/trip_counts_2*.parquet'"
RANGE = "date_local BETWEEN '2024-01-01' AND '2026-10-31'"

# City-wide trips per day and hour (~25k rows): trend, heatmap, KPIs.
con.sql(f"""
COPY (
  SELECT date_local::DATE AS date, year(date_local::DATE) AS year,
         month(date_local::DATE) AS month_num, strftime(date_local::DATE, '%b') AS month,
         isodow(date_local::DATE) AS dow, strftime(date_local::DATE, '%a') AS weekday,
         hour_local AS hour,
         sum(departures) AS trips, sum(dep_member) AS member_trips,
         sum(dep_ebike) AS ebike_trips
  FROM {TRIPS} WHERE {RANGE} GROUP BY ALL ORDER BY ALL
) TO '{OUT}/trips_hourly.csv' (HEADER)""")

# Daily weather, NY local date.
con.sql(f"""
COPY (
  SELECT (hour_utc AT TIME ZONE 'America/New_York')::DATE AS date,
         round(avg(temp_c), 1) AS avg_temp_c, round(sum(precip_mm), 1) AS rain_mm,
         CASE WHEN sum(precip_mm) >= 5 THEN 'Rainy (5mm+)' ELSE 'Dry' END AS day_type
  FROM 'data/marts/weather_hourly.parquet' GROUP BY ALL ORDER BY ALL
) TO '{OUT}/weather_daily.csv' (HEADER)""")

# Empty-station episodes: pair each 'open' with the next event for the same station and kind.
con.sql("""
CREATE TABLE ep AS
SELECT st, ts AS t0, next_ts AS t1
FROM (
  SELECT st, ev, ts,
         lead(ev) OVER w AS next_ev, lead(ts) OVER w AS next_ts
  FROM read_json_auto('data/events/*.ndjson')
  WHERE k = 'empty'
  WINDOW w AS (PARTITION BY st ORDER BY ts)
)
WHERE ev = 'open' AND next_ev = 'close'
  AND to_timestamp(ts) >= TIMESTAMPTZ '2026-08-21 00:00:00'""")

con.sql(f"""
COPY (
  SELECT s.short AS station, strftime(to_timestamp(t0), '%Y-%m-%d %H:%M') AS empty_from,
         to_timestamp(t0)::DATE AS date, hour(to_timestamp(t0)) AS hour,
         round((t1 - t0) / 60.0, 1) AS minutes_empty
  FROM ep JOIN st s ON s.id = ep.st
  WHERE t1 - t0 >= 60   -- ponytail: drops sub-minute flickers between feed polls
  ORDER BY 2
) TO '{OUT}/stockouts.csv' (HEADER)""")

# One row per station: map, top-N, empty hours vs trips.
con.sql(f"""
COPY (
  WITH t AS (
    SELECT station AS short, sum(departures) AS trips_2024_26,
           sum(departures) FILTER (WHERE date_local >= '2026-08-21') AS trips_since_aug
    FROM {TRIPS} WHERE {RANGE} GROUP BY 1
  ), e AS (
    SELECT st, count(*) AS empty_episodes, round(sum(t1 - t0) / 3600.0, 1) AS empty_hours
    FROM ep WHERE t1 - t0 >= 60 GROUP BY 1
  )
  SELECT s.short AS station, s.name, s.cap AS docks, s.lat, s.lon,
         coalesce(t.trips_2024_26, 0) AS trips_2024_26,
         coalesce(t.trips_since_aug, 0) AS trips_since_aug,
         coalesce(e.empty_episodes, 0) AS empty_episodes,
         coalesce(e.empty_hours, 0) AS empty_hours,
         CASE WHEN coalesce(t.trips_since_aug, 0) > 0 THEN
           ['1. Quietest 20%', '2. Quiet', '3. Middle', '4. Busy', '5. Busiest 20%']
           [ntile(5) OVER (PARTITION BY coalesce(t.trips_since_aug, 0) > 0 ORDER BY t.trips_since_aug)]
         END AS traffic_group
  FROM st s LEFT JOIN t USING (short) LEFT JOIN e ON e.st = s.id
  ORDER BY trips_2024_26 DESC
) TO '{OUT}/stations.csv' (HEADER)""")

for f in ["trips_hourly", "weather_daily", "stockouts", "stations"]:
    print(f, con.sql(f"SELECT count(*) FROM '{OUT}/{f}.csv'").fetchone()[0])
