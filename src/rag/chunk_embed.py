"""Chunk staging emails and store normalized pgvector embeddings in rag.email_chunks."""
import argparse
from datetime import datetime
from functools import lru_cache
import logging
from pathlib import Path
import re
import time
from typing import Any

import psycopg
from sentence_transformers import SentenceTransformer

from src.rag.settings import get_settings

logger = logging.getLogger("rag.chunk_embed")

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def get_connection():
    """Open a psycopg connection using current RAG settings."""
    cfg = get_settings()
    return psycopg.connect(**cfg.psycopg_kwargs())


@lru_cache(maxsize=2)
def get_embedder(model_name: str) -> SentenceTransformer:
    """Load and cache the SentenceTransformer model."""
    logger.info("Loading embedding model: %s", model_name)
    return SentenceTransformer(model_name)


def encode_texts(texts: list[str], model_name: str | None = None, batch_size: int | None = None) -> list[list[float]]:
    """Encode texts into L2-normalized embedding vectors."""
    if not texts:
        return []
    cfg = get_settings()
    model = get_embedder(model_name or cfg.embed_model)
    vectors = model.encode(
        texts,
        batch_size=batch_size or cfg.embed_batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def vector_to_pg_literal(vec: list[float]) -> str:
    """Format a float list as a pgvector literal string."""
    return "[" + ",".join(f"{x:.8f}" for x in vec) + "]"


def _split_oversized_unit(unit: str, chunk_size: int, overlap: int) -> list[str]:
    """Split a single long sentence/paragraph on word boundaries with overlap."""
    words = unit.split()
    if not words:
        return []

    pieces: list[str] = []
    current_words: list[str] = []
    current_len = 0

    for word in words:
        if len(word) > chunk_size:
            if current_words:
                pieces.append(" ".join(current_words))
                current_words = []
                current_len = 0
            step = max(1, chunk_size - min(overlap, chunk_size // 2))
            for i in range(0, len(word), step):
                pieces.append(word[i : i + chunk_size])
            continue

        added = len(word) + (1 if current_words else 0)
        if current_len + added > chunk_size and current_words:
            chunk = " ".join(current_words)
            pieces.append(chunk)
            # Keep trailing words up to `overlap` chars for context continuity
            tail_words: list[str] = []
            tail_len = 0
            for w in reversed(current_words):
                w_add = len(w) + (1 if tail_words else 0)
                if tail_len + w_add > overlap:
                    break
                tail_words.append(w)
                tail_len += w_add
            current_words = list(reversed(tail_words))
            current_len = tail_len

        current_words.append(word)
        current_len += len(word) + (1 if len(current_words) > 1 else 0)

    if current_words:
        pieces.append(" ".join(current_words))
    return pieces


def split_into_chunks(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Split text into ~chunk_size char chunks with ~overlap char overlap on paragraph/sentence boundaries."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    overlap = max(0, min(overlap, chunk_size - 1))

    # Break into paragraphs first, then sentences
    units: list[str] = []
    for para in re.split(r"\n\s*\n+", cleaned):
        para = para.strip()
        if not para:
            continue
        if len(para) <= chunk_size:
            units.append(para)
        else:
            for sent in SENTENCE_SPLIT_RE.split(para):
                sent = sent.strip()
                if not sent:
                    continue
                if len(sent) <= chunk_size:
                    units.append(sent)
                else:
                    units.extend(_split_oversized_unit(sent, chunk_size, overlap))

    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0

    for unit in units:
        sep = 1 if buf else 0
        if buf_len + sep + len(unit) > chunk_size and buf:
            chunk = " ".join(buf).strip()
            chunks.append(chunk)

            # Carry trailing units/text up to `overlap` chars into next chunk
            if overlap > 0:
                tail = chunk[-overlap:]
                # Snap to word boundary if possible so we don't start mid-word
                first_space = tail.find(" ")
                if 0 < first_space < len(tail) - 1:
                    tail = tail[first_space + 1 :].strip()
                if tail and len(tail) + 1 + len(unit) <= chunk_size:
                    buf = [tail]
                    buf_len = len(tail)
                else:
                    buf = []
                    buf_len = 0
            else:
                buf = []
                buf_len = 0

        buf.append(unit)
        buf_len += (1 if len(buf) > 1 else 0) + len(unit)

    if buf:
        final = " ".join(buf).strip()
        if final:
            chunks.append(final)

    return chunks


def format_email_header(
    subject: str | None,
    sender_name: str | None,
    sender_email: str | None,
    sent_at: Any,
) -> str:
    """Build a compact metadata header prepended to every chunk of an email."""
    subj = (subject or "").strip() or "(no subject)"
    if sender_name and sender_email:
        sender = f"{sender_name} <{sender_email}>"
    else:
        sender = sender_name or sender_email or "Unknown"

    if isinstance(sent_at, datetime):
        date_str = sent_at.strftime("%Y-%m-%d %H:%M")
    elif sent_at:
        date_str = str(sent_at)[:16]
    else:
        date_str = "Unknown"

    return f"Subject: {subj}\nFrom: {sender}\nDate: {date_str}"


def build_email_chunks(
    email_row: dict[str, Any],
    chunk_size: int = 800,
    overlap: int = 100,
) -> list[str]:
    """Return formatted chunk texts for one email row, or [] if body is empty."""
    body = (email_row.get("body_clean") or "").strip()
    if not body:
        return []

    header = format_email_header(
        subject=email_row.get("subject"),
        sender_name=email_row.get("sender_name"),
        sender_email=email_row.get("sender_email"),
        sent_at=email_row.get("sent_at"),
    )
    body_chunks = split_into_chunks(body, chunk_size=chunk_size, overlap=overlap)
    return [f"{header}\n\n{chunk}" for chunk in body_chunks]


def ensure_rag_schema(conn: psycopg.Connection, schema_path: str | None = None) -> None:
    """Execute sql/04_rag_schema.sql idempotently."""
    cfg = get_settings()
    path = Path(schema_path or cfg.rag_schema_sql_path)
    sql = path.read_text(encoding="utf-8")
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
    except psycopg.errors.FeatureNotSupported as exc:
        conn.rollback()
        raise RuntimeError(
            f"pgvector extension is not installed on PostgreSQL at {cfg.pg_host}:{cfg.pg_port}. "
            "Start the pgvector container (`docker compose up -d`) and set PG_PORT=5434 in .env."
        ) from exc


def embed_emails(rebuild: bool = False, email_batch_size: int = 200) -> dict[str, Any]:
    """Chunk and embed staging emails incrementally (or rebuild all) in committed batches."""
    cfg = get_settings()
    t0 = time.perf_counter()

    with get_connection() as conn:
        ensure_rag_schema(conn, cfg.rag_schema_sql_path)

        if rebuild:
            logger.info("Rebuilding rag.email_chunks from scratch")
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE rag.email_chunks RESTART IDENTITY;")
            conn.commit()

        query = """
            SELECT
                s.email_id,
                s.sent_at,
                s.sender_name,
                s.sender_email,
                s.sender_domain,
                s.subject,
                s.body_clean,
                s.category,
                s.subcategory
            FROM staging.stg_emails s
            WHERE s.body_clean IS NOT NULL
              AND BTRIM(s.body_clean) <> ''
              AND NOT EXISTS (
                  SELECT 1 FROM rag.email_chunks c WHERE c.email_id = s.email_id
              )
            ORDER BY s.sent_at NULLS LAST, s.email_id;
        """
        with conn.cursor() as cur:
            cur.execute(query)
            cols = [desc.name for desc in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]

    emails_read = len(rows)
    if emails_read == 0:
        elapsed = round(time.perf_counter() - t0, 2)
        logger.info("No new emails to embed (emails_read=0, chunks_written=0, elapsed=%.2fs)", elapsed)
        return {"emails_read": 0, "chunks_written": 0, "elapsed_seconds": elapsed}

    insert_sql = """
        INSERT INTO rag.email_chunks (
            email_id, chunk_index, chunk_text, category, subcategory,
            sender_name, sender_email, sender_domain, sent_at, subject, embedding
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
        ON CONFLICT (email_id, chunk_index) DO NOTHING;
    """

    # Pre-warm embedder before batching
    get_embedder(cfg.embed_model)

    chunks_written = 0
    total_batches = (emails_read + email_batch_size - 1) // email_batch_size

    for batch_idx, start in enumerate(range(0, emails_read, email_batch_size), start=1):
        email_batch = rows[start : start + email_batch_size]
        pending_records: list[dict[str, Any]] = []
        for row in email_batch:
            chunks = build_email_chunks(row, chunk_size=cfg.chunk_size, overlap=cfg.chunk_overlap)
            for idx, chunk_text in enumerate(chunks):
                pending_records.append({
                    "email_id": row["email_id"],
                    "chunk_index": idx,
                    "chunk_text": chunk_text,
                    "category": row["category"],
                    "subcategory": row["subcategory"],
                    "sender_name": row["sender_name"],
                    "sender_email": row["sender_email"],
                    "sender_domain": row["sender_domain"],
                    "sent_at": row["sent_at"],
                    "subject": row["subject"],
                })

        if not pending_records:
            continue

        texts = [rec["chunk_text"] for rec in pending_records]
        embeddings = encode_texts(texts, model_name=cfg.embed_model, batch_size=cfg.embed_batch_size)

        batch_params = [
            (
                rec["email_id"],
                rec["chunk_index"],
                rec["chunk_text"],
                rec["category"],
                rec["subcategory"],
                rec["sender_name"],
                rec["sender_email"],
                rec["sender_domain"],
                rec["sent_at"],
                rec["subject"],
                vector_to_pg_literal(vec),
            )
            for rec, vec in zip(pending_records, embeddings)
        ]

        # Short-lived transaction per batch avoids idle TCP disconnects during CPU encoding
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(insert_sql, batch_params)
            conn.commit()

        chunks_written += len(batch_params)
        logger.info(
            "Batch %d/%d committed (%d chunks; total written=%d)",
            batch_idx,
            total_batches,
            len(batch_params),
            chunks_written,
        )

    elapsed = round(time.perf_counter() - t0, 2)
    logger.info(
        "Embedding complete: emails_read=%d, chunks_written=%d, elapsed=%.2fs",
        emails_read,
        chunks_written,
        elapsed,
    )
    return {
        "emails_read": emails_read,
        "chunks_written": chunks_written,
        "elapsed_seconds": elapsed,
    }


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Chunk and embed staging emails into pgvector.")
    parser.add_argument("--rebuild", action="store_true", help="Truncate rag.email_chunks and re-embed all emails.")
    args = parser.parse_args()
    stats = embed_emails(rebuild=args.rebuild)
    print(stats)


if __name__ == "__main__":
    main()
