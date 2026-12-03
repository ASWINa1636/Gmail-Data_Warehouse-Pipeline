-- ============================================================
-- RAG Layer Schema (pgvector)
-- Stores chunked email text, filterable metadata, and embeddings.
-- Idempotent: safe to re-run without dropping existing chunks.
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS rag;

CREATE TABLE IF NOT EXISTS rag.email_chunks (
    chunk_id      BIGSERIAL PRIMARY KEY,
    email_id      BIGINT NOT NULL,
    chunk_index   INTEGER NOT NULL,
    chunk_text    TEXT NOT NULL,
    category      TEXT,
    subcategory   TEXT,
    sender_name   TEXT,
    sender_email  TEXT,
    sender_domain TEXT,
    sent_at       TIMESTAMPTZ,
    subject       TEXT,
    embedding     vector(384) NOT NULL,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (email_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_email_chunks_embedding_hnsw
    ON rag.email_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_email_chunks_category
    ON rag.email_chunks (category);

CREATE INDEX IF NOT EXISTS idx_email_chunks_sent_at
    ON rag.email_chunks (sent_at);

CREATE INDEX IF NOT EXISTS idx_email_chunks_sender_domain
    ON rag.email_chunks (sender_domain);

CREATE INDEX IF NOT EXISTS idx_email_chunks_email_id
    ON rag.email_chunks (email_id);

CREATE INDEX IF NOT EXISTS idx_email_chunks_fts
    ON rag.email_chunks USING gin (to_tsvector('english', chunk_text));
