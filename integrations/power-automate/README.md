
# NYC Urban Analytics — Power Automate Taxi Report

I built a Power Automate flow that sends a report when a new NYC taxi JSON file appears in Dropbox. A Python script reads the February 2024 Yellow Taxi export and uploads the report through the Dropbox API. The flow reads the JSON, emails a preview of the first five days through Gmail, and sends a separate mobile notification through Pushover.

## Prepare the report

I used `fact_taxi_daily_2024_02.csv`, exported from `wh_gold.dbo.FactTaxiDaily` in Microsoft Fabric. The script sums `trip_count` and counts the pickup zones represented on each date. The Fabric query is documented in the [Great Expectations integration](../great-expectations-telegram/README.md#data-source).

The script uses Python 3.12 and its standard library. To generate a local report, run the following command from this folder in PowerShell. Adjust the CSV path if your export is stored elsewhere.

```powershell
uv run --python 3.12 python .\export_taxi_report.py --csv ..\data\fact_taxi_daily_2024_02.csv
```

The February export contains **29 daily rows and 3,007,510 trips**. The JSON includes the date range, trip total, and daily rows in date order. Each filename includes a UTC timestamp so a fresh upload creates a new file.

## Set up Dropbox

1. Create an app with **Scoped access** and **App folder** access in the [Dropbox App Console](https://www.dropbox.com/developers/apps).
2. In **Permissions**, enable `files.content.write` and save. In **Settings**, generate an access token for the Dropbox account connected to the flow.
3. Enter the token when prompted in PowerShell.

```powershell
$env:DROPBOX_ACCESS_TOKEN = [System.Net.NetworkCredential]::new(
    '',
    (Read-Host 'Dropbox access token' -AsSecureString)
).Password
```

The script uploads to the root of the app folder, which appears under **Apps → Your app name** in Dropbox. If the folder is missing from the Power Automate picker, run one upload to initialize it. Use a fresh upload to test the saved flow.

## Configure Gmail and Pushover

I used the same Gmail SMTP connection for the report and the push notification. Set the SMTP server to `smtp.gmail.com`, port to `587`, and **Enable SSL** to **Yes**. Use your Gmail address as the username and sender, and use a [Google App Password](https://support.google.com/accounts/answer/185833) for the connection.

Sign in to [Pushover](https://pushover.net/) on your phone and register the device. Copy your personal `@pomail.net` address from the Pushover dashboard. Pushover turns a message sent to that address into a push notification.

## Configure the cloud flow

Create an **Automated cloud flow** named **NYC Taxi Daily Report** in [Power Automate](https://make.powerautomate.com/). Paste the expressions below into the **fx** editor without a leading `@`.

| Step                | Action                                                        | Setup                                                                                                                                                                                   |
| ------------------- | ------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Trigger             | Dropbox — **When a file is created (properties only)** | Select the app folder under **Apps**.                                                                                                                                             |
| Read                | Dropbox — **Get file content**                         | Set **File** to the trigger's **Id**. Set **Infer Content Type** to **No**.                                                                                     |
| Parse               | Data Operations — **Parse JSON**                       | Use the **Content** expression below. Paste `taxi-report.schema.json` into **Schema**.                                                                                    |
| Format              | Data Operations — **Create HTML table**                | Use the **From** expression below and leave **Columns** set to **Automatic**.                                                                                         |
| Email               | SMTP — **Send Email (V3)**                             | Send to the admin's email address. Use the report **Subject** and **Body** expressions below.                                                                               |
| Mobile notification | SMTP — **Send Email (V3)**                             | Reuse the Gmail connection. Set **To** to your Pushover address, **Subject** to `NYC Taxi report is ready`, and **Body** to `The daily report was sent by email.` |

The expressions use the default internal action names. If yours differ, check **Code view** for the names used in your flow.

### Parse JSON — Content

```text
base64ToJson(body('Get_file_content')?['$content'])
```

### Create HTML table — From

```text
take(body('Parse_JSON')?['daily_rows'], 5)
```

### Report email — Subject

```text
concat('NYC Taxi Daily Report | ', body('Parse_JSON')?['period_end'])
```

### Report email — Body

```text
concat(
  '<h2>NYC Taxi Daily Report</h2><p>Period: ',
  body('Parse_JSON')?['period_start'],
  ' to ',
  body('Parse_JSON')?['period_end'],
  '</p><p><strong>Total trips:</strong> ',
  string(body('Parse_JSON')?['total_trips']),
  '</p><p>First five days</p>',
  body('Create_HTML_table')
)
```

## Test the flow

Save and turn on the flow, then upload a new report from PowerShell.

```powershell
uv run --python 3.12 python .\export_taxi_report.py --csv ..\data\fact_taxi_daily_2024_02.csv --upload
```

I tested the full flow with the February export. The script printed `Dropbox upload confirmed`, and all six steps succeeded in Power Automate. I received an email titled **NYC Taxi Daily Report | 2024-02-29** with the trip total and a table for February 1–5. I also received **NYC Taxi report is ready** as a separate Pushover notification on my phone.
