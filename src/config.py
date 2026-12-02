"""
Central configuration for the pipeline. In a real deployment these
would come from environment variables / a secrets manager, not
hardcoded — kept simple here since this runs against a local
Postgres instance for the project.
"""
import os
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": os.getenv("PG_PORT", "5432"),
    "dbname": os.getenv("PG_DB", "email_warehouse"),
    "user": os.getenv("PG_USER", "etl_user"),
    "password": os.getenv("PG_PASSWORD", "etl_pass"),
}

SQLALCHEMY_URL = (
    f"postgresql+psycopg2://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}"
)

RAW_XLSX_PATH = os.getenv("RAW_XLSX_PATH", "data/gmail_emails.xlsx")
SCHEMA_SQL_PATH = "sql/01_schema.sql"
