import os
import re
from urllib.parse import quote_plus

import gspread
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


load_dotenv()


def clean_column_name(column_name):
    column_name = str(column_name).strip().lower()
    column_name = re.sub(r"[^a-z0-9]+", "_", column_name)
    column_name = column_name.strip("_")
    return column_name or "col"


def read_google_sheet():
    credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE")
    spreadsheet_url = os.getenv("SPREADSHEET_URL")
    worksheet_name = os.getenv("WORKSHEET_NAME")

    print(f"Using credentials file: {credentials_file}")
    print(f"Opening spreadsheet:    {spreadsheet_url}")
    print(f"Worksheet tab:          {worksheet_name}")

    client = gspread.service_account(filename=credentials_file)
    spreadsheet = client.open_by_url(spreadsheet_url)

    print("Available worksheet tabs:")
    for ws in spreadsheet.worksheets():
        print(f"- [{ws.title}]")

    worksheet = spreadsheet.worksheet(worksheet_name)
    records = worksheet.get_all_records()
    df = pd.DataFrame(records)
    return df


def load_to_aiven(df):
    target_table = os.getenv("TARGET_TABLE")

    if not target_table:
        raise RuntimeError("TARGET_TABLE is missing from .env")

    if df.empty:
        raise RuntimeError("Google Sheet returned 0 rows, so nothing will be loaded.")

    df = df.copy()
    df.columns = [clean_column_name(col) for col in df.columns]
    df = df.replace("", None).dropna(how="all")

    fill_columns = ["serial", "sector", "sub_sector", "sub_sub_sector"]
    existing_fill_columns = [col for col in fill_columns if col in df.columns]
    if existing_fill_columns:
        df[existing_fill_columns] = df[existing_fill_columns].ffill()

    db_user = os.getenv("DB_USER")
    db_password = quote_plus(os.getenv("DB_PASSWORD", ""))
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")

    engine = create_engine(
        f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        "?sslmode=require",
        pool_pre_ping=True,
    )

    print(f"\nLoading {len(df)} rows into Aiven table: public.{target_table}")

    df.to_sql(
        name=target_table,
        con=engine,
        schema="public",
        if_exists="replace",
        index=False,
        chunksize=1000,
        method="multi",
    )

    with engine.connect() as conn:
        count = conn.execute(text(f'SELECT COUNT(*) FROM public."{target_table}"')).scalar()

    print(f"Done. Aiven table public.{target_table} now has {count} rows.")


if __name__ == "__main__":
    df = read_google_sheet()
    print(f"\nPulled {len(df)} rows and {len(df.columns)} columns")
    print(f"Columns: {list(df.columns)}\n")
    print(df.head())

    load_to_aiven(df)