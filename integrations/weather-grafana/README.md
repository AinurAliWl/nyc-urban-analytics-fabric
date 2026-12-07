# NYC Urban Analytics — Weather and Grafana

This integration adds daily historical weather to the February 2024 Yellow Taxi analysis. A Python job runs outside Fabric. It combines daily pickup counts with temperature and precipitation and loads the result into a separate TimescaleDB database. Grafana reads the enriched data through a read-only database account.

## Sources

- **Taxi.** Use the original February CSV from the [Great Expectations integration](../great-expectations-telegram/README.md), exported from `wh_gold.dbo.FactTaxiDaily` in Microsoft Fabric. The job aggregates `trip_count` across pickup zones and rejects repeated date and zone pairs.
- **Weather.** The job requests historical weather estimates near Central Park from the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). It requests daily mean air temperature in °C and precipitation in mm. It joins the estimates to trips using New York local dates. The weather represents one location and the pickup counts cover the city.

## Run locally

1. Start Docker Desktop.
2. Copy the original CSV to `data/fact_taxi_daily_2024_02.csv`.
3. In PowerShell, open this folder and run:

```powershell
docker compose up --build -d
docker compose logs -f weather-job
```

The job starts immediately and runs again 60 seconds after each attempt. Each successful run upserts one row per local day. The original February export should produce **29 days and 3,007,510 trips**. If weather is missing for any taxi date, the job logs the issue before writing. It retries on the next scheduled run.

Press **Ctrl+C** to exit the log view. The services continue in the background. Open [NYC Taxi Trips and Weather](http://localhost:3000/d/nyc-taxi-weather/nyc-taxi-trips-and-weather) to see daily pickups, precipitation, temperature, and a descriptive comparison of average pickups with and without precipitation. The dashboard defaults to February 2024 in New York time.

To verify the row count and trip total directly in TimescaleDB:

```powershell
docker compose exec -T timescaledb psql -U weather_loader -d nyc_weather -c "SELECT COUNT(*) AS days, SUM(trip_count) AS total_trips FROM public.taxi_weather_daily;"
```

Set `SYNC_INTERVAL_SECONDS` in the PowerShell session before `docker compose up` to adjust the polling interval. The stack is configured for local use. Grafana listens on localhost and the TimescaleDB port is internal to Compose.

To stop the services and keep their volumes:

```powershell
docker compose down
```

## Demo

Show two scheduled runs in the worker logs, then the database query returning 29 days after both runs. Open the Grafana dashboard for February 2024 and point out the pickup, precipitation, and temperature panels.
