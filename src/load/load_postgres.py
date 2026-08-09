"""
Load layer: writes DataFrames into Postgres. Raw loads are
append/replace (full refresh of the landing zone); staging loads
use a truncate-and-load pattern for idempotent re-runs.
"""
import logging
import pandas as pd
from sqlalchemy import create_engine, text

import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import SQLALCHEMY_URL

logger = logging.getLogger("pipeline.load")


def get_engine():
    return create_engine(SQLALCHEMY_URL)


def run_schema_sql(engine, schema_path: str):
    logger.info(f"Applying schema from {schema_path}")
    with open(schema_path) as f:
        sql = f.read()
    with engine.begin() as conn:
        conn.execute(text(sql))
    logger.info("Schema applied")


def load_raw(engine, df: pd.DataFrame):
    logger.info(f"Loading {len(df)} rows into raw.emails")
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE raw.emails RESTART IDENTITY"))
    df.to_sql("emails", engine, schema="raw", if_exists="append", index=False)
    logger.info("raw.emails loaded")


def load_staging(engine, df: pd.DataFrame):
    logger.info(f"Loading {len(df)} rows into staging.stg_emails")
    # labels is a Python list -> Postgres TEXT[]; psycopg2/pandas needs
    # it passed as a list, to_sql handles this via the ARRAY adaptation
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE staging.stg_emails"))
    df.to_sql("stg_emails", engine, schema="staging", if_exists="append", index=False,
              method="multi", chunksize=500)
    logger.info("staging.stg_emails loaded")
