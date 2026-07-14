# Google Sheets to Aiven PostgreSQL Data Pipeline

This project was built to extract data from a selected worksheet tab inside a Google Sheet and load that data into an Aiven PostgreSQL database table.

The source Google Sheet contains multiple worksheet tabs, but the script is designed to pull only one tab at a time. The selected tab is controlled through the `WORKSHEET_NAME` value in the `.env` file.

## How the Task Was Done

The task was completed in four main steps:

1. Connect to Google Sheets using a Google Cloud service account.
2. Open the target spreadsheet using the spreadsheet URL from `.env`.
3. Select one worksheet tab by name using `WORKSHEET_NAME`.
4. Convert the worksheet records into a pandas DataFrame and upload them into Aiven PostgreSQL.

The script uses `gspread` to access Google Sheets, `pandas` to structure the sheet data, and `SQLAlchemy` with `psycopg2` to write the data into PostgreSQL.

## Project Files

### `energy_sector_metrics.py`, 'muli_cf_cm.py'

Main script used for the final workflow. It:

- Loads settings from `.env`
- Authenticates to Google Sheets using `service_account.json`
- Opens the Google Spreadsheet URL
- Selects one worksheet tab using `WORKSHEET_NAME`
- Reads the worksheet rows into a pandas DataFrame
- Loads the DataFrame into Aiven PostgreSQL

### `fetch_to_aiven_simple.py`

Similar version of the same workflow. It keeps the Google Sheets reading code minimal but does not add the Aiven upload step. It has a host errror. You are welcomed to contribute to it.

Use this file when debugging because it prints:

- Credentials file path
- Spreadsheet URL
- Worksheet tab name
- Number of rows and columns pulled
- Target Aiven table
- Final row count in the database

## Setup

### 1. Create a Virtual Environment

From VS Code PowerShell:

```powershell
cd D:\Data\Night_of_code
py -3.13 -m venv .venv
.\.venv\Scripts\activate
```

If Python 3.13 is not installed, check available versions:

```powershell
py -0
```

Then use an available version, such as Python 3.12.

### 2. Install Requirements

Install dependencies from `requirements.txt`:

```powershell
pip install -r requirements.txt
```

Required packages:

- `pandas`
- `gspread`
- `google-auth`
- `SQLAlchemy`
- `psycopg2-binary`
- `python-dotenv`

### 3. Configure Environment Variables

Create a `.env` file in the same folder as the Python script:

```env
GOOGLE_CREDENTIALS_FILE=service_account.json
SPREADSHEET_URL=https://docs.google.com/spreadsheets/d/YOUR_SPREADSHEET_ID/edit
WORKSHEET_NAME=Energy Sector Metrics

DB_HOST=your-aiven-host
DB_PORT=your-aiven-port
DB_NAME=defaultdb
DB_USER=avnadmin
DB_PASSWORD=your-password
TARGET_TABLE=squad9
```

Do not commit `.env` or `service_account.json` to GitHub because they contain private credentials.

### 4. Grant Google Sheet Access

Share the Google Sheet with the service account email found in `service_account.json`.

The email looks like this:

```text
something@your-project.iam.gserviceaccount.com
```

Give it Viewer access or higher.

## Selecting the Worksheet

Only one tab is extracted at a time. Set this in `.env`:

```env
WORKSHEET_NAME=Exact Tab Name
```

The name must match the Google Sheets tab exactly, including spaces, punctuation, and spelling.

If you get this error:

```text
gspread.exceptions.WorksheetNotFound
```

print the available tab names:

```python
print("Available worksheet tabs:")
for ws in spreadsheet.worksheets():
    print(f"- [{ws.title}]")
```

Then copy the exact tab name into `.env`.

## Running the Data Pipeline

From VS Code PowerShell:

```powershell
cd D:\Data\Night_of_code
.\.venv\Scripts\activate
python energy_sector_metrics.py
```

Or, if using the simpler script:

```powershell
python fetch_to_aiven_simple.py // This has a host error. Solve when posiible.
```

Successful output should include something like:

```text
Pulled 100 rows and 8 columns
Loading 100 rows into Aiven table: public.squad9
Done. Aiven table public.squad9 now has 100 rows.
```

## Loading a Different Sheet

To load a different Google Sheets tab, change:

```env
WORKSHEET_NAME=Another Tab Name
```

If the new sheet should go into a different Aiven table, also change:

```env
TARGET_TABLE=another_table_name
```

If the script uses `if_exists="replace"`, running it again will replace the existing table with the new data.

## Troubleshooting

### `WorksheetNotFound`

The tab name in `.env` does not exactly match the Google Sheets tab name.

### Data Prints in Terminal but Does Not Appear in Aiven

Make sure the script calls the database upload function:

```python
load_to_aiven(df)
```

Also check that you are looking in:

```text
Database: defaultdb
Schema: public
Table: value of TARGET_TABLE
```

### Virtual Environment Problems

Create a clean environment:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

If Python 3.13 is not installed, check available versions:

```powershell
py -0
```

Then use Python 3.12 or another installed stable version.

## Git Safety

Add this to `.gitignore`:

```gitignore
.venv/
venv/
.venv2/
__pycache__/
.env
service_account.json
```

This keeps private credentials and local virtual environments out of GitHub.
