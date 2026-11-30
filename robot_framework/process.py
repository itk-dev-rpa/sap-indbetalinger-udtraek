"""This module contains the main process of the robot."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pyodbc

from OpenOrchestrator.orchestrator_connection.connection import OrchestratorConnection
from itk_dev_shared_components.sap import multi_session, gridview_util

from robot_framework import config


def process(orchestrator_connection: OrchestratorConnection) -> None:
    """Do the primary process of the robot."""
    orchestrator_connection.log_trace("Running process.")

    conn = pyodbc.connect(
        f"DRIVER={{{config.DRIVER}}};"
        f"SERVER={config.SERVER};"
        f"DATABASE={config.DATABASE};"
        "Trusted_Connection=yes;"
    )

    try:
        date_from, date_to = get_date_range(conn)
        if date_from > date_to:
            orchestrator_connection.log_info("All days are already in the database. Nothing to extract.")
            return
        orchestrator_connection.log_info(f"Extracting days {date_from} to {date_to}")

        data = get_sap_data(date_from, date_to)
        data = clean_data(data)

        insert_data(conn, data)
        orchestrator_connection.log_info(f"Inserted {len(data)} rows.")
    finally:
        conn.close()


def insert_data(conn: pyodbc.Connection, data: list[dict]) -> None:
    """Insert the rows into the database table. Column names are taken from the dict keys."""
    if not data:
        return

    columns = list(data[0].keys())
    column_sql = ", ".join(f"[{c}]" for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO [{config.SCHEMA}].[{config.TABLE}] ({column_sql}) VALUES ({placeholders})"

    cursor = conn.cursor()
    cursor.fast_executemany = True
    cursor.executemany(sql, [[row[c] for c in columns] for row in data])
    conn.commit()


def get_date_range(conn: pyodbc.Connection) -> tuple[date, date]:
    """Return the range of days to extract: from the day after the latest Udligningsdato
    in the database (at most LOOKBACK_DAYS back) up to and including yesterday.
    If date_from is after date_to there is nothing to extract.
    """
    date_to = date.today() - timedelta(days=1)
    date_from = date.today() - timedelta(days=config.LOOKBACK_DAYS)

    cursor = conn.cursor()
    cursor.execute(f"SELECT MAX(Udligningsdato) FROM [{config.SCHEMA}].[{config.TABLE}]")
    latest = cursor.fetchone()[0]

    if latest is not None:
        date_from = max(date_from, latest + timedelta(days=1))

    return date_from, date_to



def get_sap_data(date_from: date, date_to: date) -> list[dict]:
    """Search zdkd_rapport_indb for payments cleared in the date range and return the rows as dicts.
    Returns an empty list if the search finds nothing.
    """
    session = multi_session.get_all_sap_sessions()[0]

    session.startTransaction("zdkd_rapport_indb")

    # Search for data
    session.findById("wnd[0]/usr/ctxtS_AUGDT-LOW").text = date_from.strftime("%d.%m.%Y")
    session.findById("wnd[0]/usr/ctxtS_AUGDT-HIGH").text = date_to.strftime("%d.%m.%Y")
    session.findById("wnd[0]/usr/ctxtP_LAYOUT").text = "/DEFAULT"
    session.findById("wnd[0]/tbar[1]/btn[8]").press()

    # If the search is empty the grid never appears and SAP says so in the status bar
    grid = session.findById("wnd[0]/usr/cntlZDKD_PAYMENTS/shellcont/shell", False)
    if grid is None:
        status_bar = session.findById("wnd[0]/sbar")
        # Error/abort messages mean something went wrong
        if status_bar.MessageType in ("E", "A"):
            raise RuntimeError(f"SAP search failed: {status_bar.Text}")
        return []

    # Extract data
    data = gridview_util.get_all_rows(grid)
    headers = clean_headers(gridview_util.get_column_titles(grid))

    # Convert to dicts
    return [dict(zip(headers, row)) for row in data]


def clean_headers(headers: list[str]) -> list[str]:
    """Rename duplicate headers and replace spaces and dashes with underscores."""
    # There are two columns named "Specifikation aftale". Number them to keep them apart.
    # They are renamed to match the existing db schema.
    renamed = []
    spec_count = 0
    for h in headers:
        if h == "Specifikation aftale":
            spec_count += 1
            h = f"Specifikation_af_aftaleindhold_{spec_count}"
        renamed.append(h)

    return [h.replace(" ", "_").replace("-", "_") for h in renamed]


def clean_data(data: list[dict]) -> list[dict]:
    """Remove test rows and excluded columns, and parse date and amount columns."""
    # Remove test rows
    data = [row for row in data if "test" not in row[config.TEST_FILTER_COL].lower()]

    # Remove excluded columns
    data = [
        {k: v for k, v in row.items() if k not in config.EXCLUDE}
        for row in data
    ]

    # Parse date columns
    for row in data:
        for col in config.DATE_COLS:
            value = row[col].strip()
            row[col] = datetime.strptime(value, "%d.%m.%Y").date() if value else None

    # Parse amount columns, e.g. "1.160.614,60-" -> Decimal("-1160614.60")
    for row in data:
        for col in config.AMOUNT_COLS:
            value = row[col].strip()
            if not value:
                row[col] = None
                continue
            negative = value.endswith("-")
            value = value.rstrip("-").replace(".", "").replace(",", ".")
            amount = Decimal(value)
            row[col] = -amount if negative else amount

    return data


if __name__ == '__main__':
    import os
    import uuid
    conn_string = os.getenv("OpenOrchestratorConnString")
    crypto_key = os.getenv("OpenOrchestratorKey")
    oc = OrchestratorConnection("SAP indebetalinger", conn_string, crypto_key, '', "trigger_id", uuid.uuid4())
    process(oc)
