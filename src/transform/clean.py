"""
Transformation layer: turns raw landing-zone rows into clean,
typed, deduplicated staging rows. Handles:
  - date parsing across inconsistent formats/timezones
  - sender name/email/domain extraction
  - HTML/zero-width-space noise stripping from bodies
  - label normalization into arrays + boolean flags
  - rule-based categorization (placement / academic_ops / learning /
    promotional / personal / other)
"""
import hashlib
import logging
import re
import pandas as pd
from email.utils import parseaddr
from dateutil import parser as dateparser

logger = logging.getLogger("pipeline.transform")

ZERO_WIDTH_RE = re.compile(r"[\u200c\u200b\u00a0\u00ad]")
WHITESPACE_RE = re.compile(r"\s+")

# --- Category rules -------------------------------------------------
# Ordered rule list: (category, subcategory, predicate)
# Applied top to bottom, first match wins. Rules combine sender
# domain/address, subject keywords, and label signals — mirrors how
# a real rules-based classifier stage would work before ever
# reaching for an ML model.

PLACEMENT_SENDERS = ("haveloc.com", "careercenter", "career_centre", "career.")
LEARNING_SENDERS = ("nptel.iitm.ac.in", "eduskillsfoundation.org", "kaggle.com",
                     "isro", "coursera", "udemy", "cic.cobotics")
ACADEMIC_OPS_SENDERS = ("srmist.edu.in", "evarsity")
PROMO_KEYWORDS = ("off", "sale", "cashback", "discount", "deal", "% off", "emi")


def _s(val) -> str:
    """Coerce any pandas cell (incl. NaN floats) to a safe string."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return str(val)


def _classify(sender_domain: str, sender_email: str, subject: str, labels: list) -> tuple:
    s_domain = _s(sender_domain).lower()
    s_email = _s(sender_email).lower()
    subj = _s(subject).lower()
    labels_lower = [l.lower() for l in (labels or [])]

    # Placement / career notices (Haveloc portal, SRM career centre)
    if any(k in s_domain or k in s_email for k in PLACEMENT_SENDERS):
        if "attendance" in subj:
            return "placement", "test_attendance"
        if "result" in subj or "selected" in subj:
            return "placement", "result"
        if "new job" in subj or "job:" in subj:
            return "placement", "job_alert"
        return "placement", "notice"

    # Academic operations (attendance, admin notices from SRM depts)
    if any(k in s_domain for k in ACADEMIC_OPS_SENDERS):
        if "attendance" in subj:
            return "academic_ops", "attendance"
        if any(k in s_domain for k in ("director.sports", "dean.", "head.")):
            return "academic_ops", "department_notice"
        return "academic_ops", "general"

    # Learning platforms
    if any(k in s_domain for k in LEARNING_SENDERS):
        return "learning", "course_platform"

    # Promotional / marketing
    if "category promotions" in labels_lower or any(k in subj for k in PROMO_KEYWORDS):
        return "promotional", "marketing"

    if "category forums" in labels_lower:
        return "forums", "mailing_list"

    if "category personal" in labels_lower:
        return "personal", "general"

    return "other", "unclassified"


def _parse_date(raw: str):
    raw = _s(raw)
    if not raw:
        return None
    try:
        return dateparser.parse(raw)
    except (ValueError, TypeError, OverflowError):
        logger.warning(f"Failed to parse date: {raw!r}")
        return None


def _split_sender(raw: str):
    raw = _s(raw)
    if not raw:
        return None, None, None
    name, addr = parseaddr(raw)
    name = name.strip() or None
    addr = addr.strip().lower() or None
    domain = addr.split("@")[-1] if addr and "@" in addr else None
    return name, addr, domain


def _clean_body(raw: str) -> str:
    raw = _s(raw)
    if not raw:
        return ""
    text = ZERO_WIDTH_RE.sub(" ", raw)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def _make_email_id(row) -> int:
    """Stable synthetic key: prefer message_id, fall back to a hash
    of date+sender+subject so dedup is possible even without one.
    NOTE: pandas NaN floats are truthy in Python, so `x or default`
    silently breaks here unless NaN is checked explicitly first."""
    msg_id = _s(row.message_id_raw)
    basis = msg_id if msg_id else f"{row.date_raw}|{row.from_raw}|{row.subject_raw}"
    return int(hashlib.sha256(str(basis).encode("utf-8")).hexdigest()[:15], 16)


def transform(df: pd.DataFrame) -> pd.DataFrame:
    logger.info(f"Transforming {len(df)} raw rows")
    out_rows = []

    for row in df.itertuples(index=False):
        sender_name, sender_email, sender_domain = _split_sender(row.from_raw)
        sent_at = _parse_date(row.date_raw)
        labels = [l.strip() for l in _s(row.labels_raw).split(",") if l.strip()]
        body_clean = _clean_body(row.body_raw)
        category, subcategory = _classify(sender_domain, sender_email, row.subject_raw, labels)

        out_rows.append({
            "email_id": _make_email_id(row),
            "sent_at": sent_at,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "sender_domain": sender_domain,
            "to_email": _s(row.to_raw) or None,
            "subject": _s(row.subject_raw) or None,
            "labels": labels,
            "is_unread": "Unread" in labels,
            "is_important": "Important" in labels,
            "has_attachment": bool(_s(row.attachments_raw)),
            "body_clean": body_clean,
            "body_char_count": len(body_clean),
            "category": category,
            "subcategory": subcategory,
            "message_id": _s(row.message_id_raw) or None,
        })

    result = pd.DataFrame(out_rows)
    before = len(result)
    result = result.drop_duplicates(subset=["email_id"])
    logger.info(f"Deduplicated {before - len(result)} rows; {len(result)} remain")
    return result


if __name__ == "__main__":
    import sys
    sys.path.append("..")
    from extract.extract_emails import extract_from_excel
    logging.basicConfig(level=logging.INFO)
    raw = extract_from_excel("../../data/gmail_emails.xlsx")
    clean = transform(raw)
    print(clean[["sent_at", "sender_domain", "category", "subcategory"]].head(15))
    print("\nCategory distribution:")
    print(clean["category"].value_counts())
