"""
Prefect flow orchestrating the email data pipeline end to end:

    extract (xlsx) -> load raw -> transform -> load staging -> build marts

Run with:  python flow.py
Each stage is a Prefect task, so failures, retries, and run history
are tracked automatically and visible in the Prefect UI (`prefect
server start` + this script run against it).
"""
import logging
import sys
import os

os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")
os.environ.setdefault("PREFECT_TELEMETRY_ENABLED", "false")

sys.path.append(os.path.dirname(__file__))
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))

from prefect import flow, task, get_run_logger
from prefect.cache_policies import NO_CACHE

from extract.extract_emails import extract_from_excel
from transform.clean import transform
from load.load_postgres import get_engine, run_schema_sql, load_raw, load_staging
from config import RAW_XLSX_PATH, SCHEMA_SQL_PATH
from src.rag.chunk_embed import embed_emails

from sqlalchemy import text

logging.basicConfig(level=logging.INFO)


@task(retries=1, retry_delay_seconds=5, cache_policy=NO_CACHE)
def t_apply_schema():
    logger = get_run_logger()
    engine = get_engine()
    run_schema_sql(engine, SCHEMA_SQL_PATH)
    logger.info("Schema ready")
    return engine


@task(retries=2, retry_delay_seconds=10, cache_policy=NO_CACHE)
def t_extract():
    logger = get_run_logger()
    df = extract_from_excel(RAW_XLSX_PATH)
    logger.info(f"Extracted {len(df)} rows from {RAW_XLSX_PATH}")
    return df


@task(cache_policy=NO_CACHE)
def t_load_raw(engine, raw_df):
    logger = get_run_logger()
    load_raw(engine, raw_df)
    logger.info("Raw layer loaded")


@task(cache_policy=NO_CACHE)
def t_transform(raw_df):
    logger = get_run_logger()
    clean_df = transform(raw_df)
    logger.info(f"Transformed to {len(clean_df)} clean rows")
    return clean_df


@task(cache_policy=NO_CACHE)
def t_load_staging(engine, clean_df):
    logger = get_run_logger()
    load_staging(engine, clean_df)
    logger.info("Staging layer loaded")


@task(cache_policy=NO_CACHE)
def t_build_marts(engine):
    logger = get_run_logger()
    with open("sql/02_build_marts.sql") as f:
        sql = f.read()
    with engine.begin() as conn:
        conn.execute(text(sql))
    logger.info("Marts rebuilt")


@task(retries=1, retry_delay_seconds=10, cache_policy=NO_CACHE)
def embed_new_emails():
    logger = get_run_logger()
    stats = embed_emails(rebuild=False)
    logger.info(
        f"Embedded new emails: read={stats['emails_read']}, "
        f"chunks_written={stats['chunks_written']}, elapsed={stats['elapsed_seconds']}s"
    )
    return stats


@task(cache_policy=NO_CACHE)
def t_validate(engine):
    logger = get_run_logger()
    with engine.connect() as conn:
        raw_count = conn.execute(text("SELECT COUNT(*) FROM raw.emails")).scalar()
        stg_count = conn.execute(text("SELECT COUNT(*) FROM staging.stg_emails")).scalar()
        fct_count = conn.execute(text("SELECT COUNT(*) FROM marts.fct_emails")).scalar()
        chunk_count = conn.execute(text("SELECT COUNT(*) FROM rag.email_chunks")).scalar()
        orphan_chunks = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM rag.email_chunks c
                WHERE NOT EXISTS (
                    SELECT 1 FROM staging.stg_emails s WHERE s.email_id = c.email_id
                )
                """
            )
        ).scalar()
    logger.info(
        f"Validation: raw={raw_count}, staging={stg_count}, fct={fct_count}, "
        f"rag_chunks={chunk_count}, orphan_chunks={orphan_chunks}"
    )
    if stg_count == 0 or fct_count == 0:
        raise ValueError("Pipeline produced empty staging/mart tables")
    if chunk_count == 0:
        raise ValueError("Pipeline produced 0 rows in rag.email_chunks")
    if orphan_chunks > 0:
        raise ValueError(f"Found {orphan_chunks} embedded chunks missing from staging.stg_emails")
    return {
        "raw": raw_count,
        "staging": stg_count,
        "fct": fct_count,
        "rag_chunks": chunk_count,
    }


@flow(name="gmail-email-warehouse-pipeline", log_prints=True)
def email_pipeline():
    engine = t_apply_schema()
    raw_df = t_extract()
    t_load_raw(engine, raw_df)
    clean_df = t_transform(raw_df)
    t_load_staging(engine, clean_df)
    t_build_marts(engine)
    embed_new_emails()
    counts = t_validate(engine)
    print(f"Pipeline complete. Row counts: {counts}")
    return counts


if __name__ == "__main__":
    email_pipeline()
