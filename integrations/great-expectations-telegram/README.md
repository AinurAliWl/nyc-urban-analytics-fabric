# NYC Urban Analytics — Great Expectations and Telegram

I added a Telegram interface to the data quality checks for the NYC Yellow Taxi Gold export. The bot reads a CSV export from Microsoft Fabric, runs a Great Expectations suite, and returns a report in the Telegram chat.

## Data source

The input is `wh_gold.dbo.FactTaxiDaily` from the NYC Urban Analytics workspace. Each row represents a pickup date and a taxi zone. In the `wh_gold` Warehouse SQL editor, run this query for February 2024.

```sql
SELECT
    date_key,
    pickup_location_id,
    trip_count,
    total_amount_usd
FROM dbo.FactTaxiDaily
WHERE date_key >= 20240201
  AND date_key < 20240301
ORDER BY date_key, pickup_location_id;
```

Export the result as a UTF-8 CSV with column headers and save it as `data/fact_taxi_daily_2024_02.csv` next to the Python scripts. The February export used for the demonstration has 6,499 rows. The scripts read this local file after export.

## Quality rules

- The export contains at least one row.
- The pickup date is present.
- The pickup zone ID is present.
- Each combination of `date_key` and `pickup_location_id` is unique.
- The trip count is present.
- The trip count is positive.

## Set up on Windows

Run the commands in PowerShell from this integration directory. The example uses Python 3.12 and uv.

```powershell
uv venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe .\validate_taxi.py
```

The original export returned `Rows: 6,499` and `Passed: 6/6`.

## Prepare the demonstration copy

This command appends the first row to a separate copy of the export.

```powershell
@'
import pandas as pd

from validate_taxi import DEFAULT_CSV

data = pd.read_csv(DEFAULT_CSV, sep=None, engine="python", encoding="utf-8-sig")
demo = pd.concat([data, data.head(1)], ignore_index=True)
demo.to_csv(DEFAULT_CSV.with_name("fact_taxi_daily_2024_02_demo.csv"), index=False)
'@ | .\.venv\Scripts\python.exe -
```

## Run the Telegram bot

Create a bot with [BotFather](https://t.me/BotFather). Enter its token when prompted by the first command, then start the bot in the same PowerShell session. The token is stored in the session's `TELEGRAM_BOT_TOKEN` environment variable.

```powershell
$env:TELEGRAM_BOT_TOKEN = [System.Net.NetworkCredential]::new(
    '',
    (Read-Host 'Telegram bot token' -AsSecureString)
).Password

.\.venv\Scripts\python.exe .\bot.py
```

Open a private chat with the bot and send one of the following commands.

| Command | What it does | Observed result |
| --- | --- | --- |
| `/start` | Shows the available commands | Help message |
| `/quality` | Checks the Fabric export | 6,499 rows and 6 of 6 rules passed |
| `/quality_demo` | Checks the copy with one added duplicate | 6,500 rows and 5 of 6 rules passed |

The uniqueness rule reports two unexpected rows in the demo because the original row and its duplicate share the same date and pickup zone. Press **Ctrl+C** in PowerShell to stop the bot.
