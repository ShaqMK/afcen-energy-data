import os
import re

import pandas as pd
import gspread
import psycopg2

from dotenv import load_dotenv
from sqlalchemy import create_engine
from urllib.parse import quote_plus


# Load environment variables from .env file
load_dotenv()


def clean_column_name(column_name):
    """
    Convert column names into PostgreSQL-friendly format.

    Example:
    'Student ID' becomes 'student_id'
    'Amount Paid (KES)' becomes 'amount_paid_kes'
    """
    column_name = str(column_name).strip().lower()
    column_name = re.sub(r"[^a-z0-9]+", "_", column_name)
    column_name = column_name.strip("_")
    return column_name or "col"


def check_environment():
    """
    Verify all required environment variables are set before doing any work.
    Failing here with a clear message beats a cryptic crash later.
    """
    required = [
        "GOOGLE_CREDENTIALS_FILE",
        "SPREADSHEET_URL",
        "WORKSHEET_NAME",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "TARGET_TABLE",
    ]
    missing = [var for var in required if not os.getenv(var)]
    if missing:
        raise RuntimeError(
            f"Missing environment variables: {', '.join(missing)}. "
            "Check your .env file."
        )

    credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE")
    if not os.path.exists(credentials_file):
        raise RuntimeError(
            f"Credentials file not found: {credentials_file}. "
            "Download the service account JSON from the Google Cloud console."
        )


def read_google_sheet():
    """
    Connect to Google Sheets and read data into a pandas DataFrame.
    """
    credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE")
    spreadsheet_url = os.getenv("SPREADSHEET_URL")
    worksheet_name = os.getenv("WORKSHEET_NAME")

    # Authenticate using the service account JSON file
    client = gspread.service_account(filename=credentials_file)

    # Open the Google Sheet by URL
    spreadsheet = client.open_by_url(spreadsheet_url)

    # Select the worksheet/tab
    worksheet = spreadsheet.worksheet(worksheet_name)

    # Read all rows as records (first row is treated as headers)
    records = worksheet.get_all_records()

    # Convert records to pandas DataFrame
    df = pd.DataFrame(records)

    if df.empty:
        raise RuntimeError(
            f"Worksheet '{worksheet_name}' returned no data. "
            "Check that the sheet has a header row and at least one data row."
        )

    return df



conn = psycopg2.connect(
    host = os.getenv("DB_HOST"),
    port = os.getenv("DB_PORT"),
    database = os.getenv("DB_NAME"),
    user = os.getenv("DB_USER"),
    password = quote_plus(os.getenv("DB_PASSWORD"))
)

cursor = conn.cursor()

create_table_query = """
CREATE TABLE IF NOT EXISTS energysector (
    id SERIAL PRIMARY KEY,
    sector TEXT,
    sub_sector TEXT,
    sub_sub_sector TEXT,
    metric TEXT,
    unit TEXT,
    description TEXT,
    significance TEXT,
    potential_sources TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

cursor.execute(create_table_query)

conn.commit()

cursor.close()
conn.close()

print("Table created successfully.")



def load_to_postgres(df):
    """
    Load the pandas DataFrame into PostgreSQL.
    """
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    db_password = quote_plus(os.getenv("DB_PASSWORD"))
    target_table = os.getenv("TARGET_TABLE")

    # Create PostgreSQL connection using SQLAlchemy.
    # sslmode=require is mandatory for Aiven (all connections must use TLS).
    engine = create_engine(
        f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        "?sslmode=require",
        pool_pre_ping=True,
    )

    # Clean column names
    df.columns = [clean_column_name(col) for col in df.columns]

    # Replace empty strings with NULL values
    # (gspread returns empty cells as "", not NaN)
    df = df.replace("", None)

    # Drop rows that are entirely empty
    df = df.dropna(how="all")

    df[['Serial', 'Sector', 'Sub Sector', 'Sub-Sub Sector']] = (
    df[['Serial', 'Sector', 'Sub Sector', 'Sub-Sub Sector']].ffill()
) # Feed forward

    # Load data into PostgreSQL
    df.to_sql(
        name=target_table,
        con=engine,
        if_exists="replace",   # options: fail, replace, append
        index=False,
        chunksize=1000,
        method="multi",
    )

    print(f"Successfully loaded {len(df)} rows into PostgreSQL table: {target_table}")


def main():
    check_environment()

    df = read_google_sheet()

    print("Preview of data from Google Sheet:")
    print(df.head())

    load_to_postgres(df)


if __name__ == "__main__":
    main()