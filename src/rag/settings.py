"""Configuration for the Ask My Inbox RAG pipeline and API."""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class RagSettings:
    pg_host: str = os.getenv("PG_HOST", "localhost")
    pg_port: int = int(os.getenv("PG_PORT", "5432"))
    pg_db: str = os.getenv("PG_DB", "email_warehouse")
    pg_user: str = os.getenv("PG_USER", "etl_user")
    pg_password: str = os.getenv("PG_PASSWORD", "etl_pass")

    embed_model: str = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    embed_dim: int = int(os.getenv("EMBED_DIM", "384"))
    embed_batch_size: int = int(os.getenv("EMBED_BATCH_SIZE", "64"))
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "800"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "100"))
    top_k: int = int(os.getenv("RAG_TOP_K", "5"))

    llm_provider: str = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "60"))

    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")

    rag_schema_sql_path: str = os.getenv("RAG_SCHEMA_SQL_PATH", "sql/04_rag_schema.sql")

    def psycopg_kwargs(self) -> dict:
        return {
            "host": self.pg_host,
            "port": self.pg_port,
            "dbname": self.pg_db,
            "user": self.pg_user,
            "password": self.pg_password,
        }


def get_settings() -> RagSettings:
    """Return fresh settings read from environment variables."""
    return RagSettings(
        pg_host=os.getenv("PG_HOST", "localhost"),
        pg_port=int(os.getenv("PG_PORT", "5432")),
        pg_db=os.getenv("PG_DB", "email_warehouse"),
        pg_user=os.getenv("PG_USER", "etl_user"),
        pg_password=os.getenv("PG_PASSWORD", "etl_pass"),
        embed_model=os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        embed_dim=int(os.getenv("EMBED_DIM", "384")),
        embed_batch_size=int(os.getenv("EMBED_BATCH_SIZE", "64")),
        chunk_size=int(os.getenv("CHUNK_SIZE", "800")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "100")),
        top_k=int(os.getenv("RAG_TOP_K", "5")),
        llm_provider=os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2"),
        llm_timeout=float(os.getenv("LLM_TIMEOUT", "60")),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        rag_schema_sql_path=os.getenv("RAG_SCHEMA_SQL_PATH", "sql/04_rag_schema.sql"),
    )


settings = get_settings()
