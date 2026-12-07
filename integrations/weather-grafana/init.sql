CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE public.taxi_weather_daily (
    observed_at timestamptz PRIMARY KEY,
    trip_count bigint NOT NULL CHECK (trip_count > 0),
    mean_temperature_c double precision NOT NULL,
    precipitation_mm double precision NOT NULL CHECK (precipitation_mm >= 0)
);

SELECT create_hypertable(
    'public.taxi_weather_daily',
    by_range('observed_at'),
    if_not_exists => TRUE
);

\getenv grafana_password GRAFANA_DB_PASSWORD
CREATE ROLE grafana_reader LOGIN PASSWORD :'grafana_password';
GRANT USAGE ON SCHEMA public TO grafana_reader;
GRANT SELECT ON public.taxi_weather_daily TO grafana_reader;
