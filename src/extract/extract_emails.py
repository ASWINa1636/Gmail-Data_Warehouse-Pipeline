"""
Extraction layer: pulls the raw Gmail export into a DataFrame with
zero business logic applied. This function is the only place that
knows about the source file format — swap this out later for a
Gmail API pull and nothing downstream needs to change.
"""
import pandas as pd
import logging

logger = logging.getLogger("pipeline.extract")

RAW_COLUMNS = [
    "date_raw", "from_raw", "to_raw", "cc_raw", "bcc_raw",
    "subject_raw", "labels_raw", "attachments_raw", "body_raw", "message_id_raw",
]


def extract_from_excel(path: str) -> pd.DataFrame:
    logger.info(f"Extracting raw emails from {path}")
    df = pd.read_excel(path, engine="openpyxl")
    df.columns = RAW_COLUMNS
    logger.info(f"Extracted {len(df)} raw rows")
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    df = extract_from_excel("../../data/gmail_emails.xlsx")
    print(df.head())
    print(f"\nShape: {df.shape}")
