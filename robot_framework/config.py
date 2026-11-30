"""This module contains configuration constants used across the framework"""

# The number of times the robot retries on an error before terminating.
MAX_RETRY_COUNT = 3

# Whether the robot should be marked as failed if MAX_RETRY_COUNT is reached.
FAIL_ROBOT_ON_TOO_MANY_ERRORS = True

# Error screenshot config
SMTP_SERVER = "smtp.adm.aarhuskommune.dk"
SMTP_PORT = 25
SCREENSHOT_SENDER = "robot@friend.dk"

# Constant/Credential names
ERROR_EMAIL = "Error Email"
SAP = "SAP Indbetalinger udtræk"

# Constants
SERVER   = "srvsqlhotel05"
DATABASE = "BackDataLake-Test"
SCHEMA   = "sap"
TABLE    = "Indbetalinger_test"
DRIVER   = "ODBC Driver 17 for SQL Server"

LOOKBACK_DAYS = 7  # how many days back (excluding today) to check for missing data

TEST_FILTER_COL = "Nummer_i_basissystem"  # rows containing "test" here are removed
EXCLUDE     = ["ID_nummer", "Fornavn", "Efternavn", "Anvendelsestekst", "Nummer_i_basissystem"]
DATE_COLS   = ["Registreringsdato", "Bogføringsdato", "Udligningsdato", "Valørdato"]
AMOUNT_COLS = ["Beløb"]
