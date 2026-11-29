from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional
import os

# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------
# All persistent state lives under <backend>/{data,uploads,models,...} by
# default so the project runs out of the box on macOS / Linux / Windows
# without Docker. Docker (or any other host) can override each path via the
# matching environment variable (KF_DATA_DIR, KF_MODELS_DIR, etc.) — the
# Dockerfile sets these to /app/... for backwards compatibility.

_BACKEND_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def _resolve_dir(env_var: str, default_subdir: str) -> str:
    """Return a path from ``env_var`` if set, else ``<backend>/<default_subdir>``."""
    value = os.environ.get(env_var)
    if value:
        return value
    return os.path.join(_BACKEND_ROOT, default_subdir)


class Settings(BaseSettings):
    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Knowledge Fabric"

    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database Configuration
    DATABASE_URL: Optional[str] = None
    PLATFORM_DB_PATH: str = os.path.join(
        _resolve_dir("KF_DATA_DIR", "data"), "weave_platform.db"
    )

    # Graph & retrieval (Phases 3–4)
    USE_GRAPH_RETRIEVAL: bool = os.environ.get("USE_GRAPH_RETRIEVAL", "false").lower() in (
        "1", "true", "yes",
    )
    GRAPH_STORAGE_BACKEND: str = os.environ.get("GRAPH_STORAGE_BACKEND", "postgres")
    # Phase 2 — sampled instance nodes persisted with the canonical graph.
    # Keep this small: large ITSM/claims seeds + per-row ORM inserts previously
    # made "Build Graph" appear stuck at 30% and saturated local/AZ VMs.
    INSTANCE_GRAPH_PER_TABLE_LIMIT: int = int(os.environ.get("INSTANCE_GRAPH_PER_TABLE_LIMIT", "8"))
    INSTANCE_GRAPH_ENABLED: bool = os.environ.get("INSTANCE_GRAPH_ENABLED", "true").lower() in (
        "1", "true", "yes", "on",
    )
    # Meta / edge-list tables explode sampling and are not useful as instances.
    INSTANCE_GRAPH_SKIP_TABLES: str = os.environ.get(
        "INSTANCE_GRAPH_SKIP_TABLES",
        "relationships,relationship,edges,links",
    )
    NEO4J_URI: Optional[str] = os.environ.get("NEO4J_URI")
    NEO4J_USER: Optional[str] = os.environ.get("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: Optional[str] = os.environ.get("NEO4J_PASSWORD")
    STARDOG_ENDPOINT: Optional[str] = os.environ.get("STARDOG_ENDPOINT")
    STARDOG_DATABASE: Optional[str] = os.environ.get("STARDOG_DATABASE")
    STARDOG_USERNAME: Optional[str] = os.environ.get("STARDOG_USERNAME")
    STARDOG_PASSWORD: Optional[str] = os.environ.get("STARDOG_PASSWORD")

    # Job worker
    ENABLE_JOB_WORKER: bool = os.environ.get("ENABLE_JOB_WORKER", "true").lower() in (
        "1", "true", "yes",
    )
    JOB_POLL_INTERVAL_SECONDS: float = float(os.environ.get("JOB_POLL_INTERVAL_SECONDS", "2"))

    # Vector Database Configuration
    CHROMA_PERSIST_DIRECTORY: str = _resolve_dir("KF_CHROMA_DIR", "chroma_db")

    # Model Configuration
    MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    # ----- Storage roots (used by knowledge / ontology / training / models) -----
    # Persistent JSON state (fabrics.json, trained_models.json, …).
    DATA_DIR: str = _resolve_dir("KF_DATA_DIR", "data")
    # Trained / fine-tuned model artifacts.
    MODELS_DIR: str = _resolve_dir("KF_MODELS_DIR", "models")

    # ----- Embeddings (Release 2.0) -----
    # onnx-minilm (default, semantic) | sentence-transformers | hash (lexical, tests only).
    EMBEDDING_PROVIDER: str = os.environ.get("EMBEDDING_PROVIDER", "onnx-minilm")
    # Where embedding model files are kept so they survive container recreation.
    EMBEDDING_MODEL_DIR: str = os.environ.get(
        "EMBEDDING_MODEL_DIR",
        os.path.join(_resolve_dir("KF_MODELS_DIR", "models"), "embeddings"),
    )
    EMBEDDING_AUTO_DOWNLOAD: bool = os.environ.get("EMBEDDING_AUTO_DOWNLOAD", "true").lower() in (
        "1", "true", "yes", "on",
    )
    EMBEDDING_BATCH_SIZE: int = int(os.environ.get("EMBEDDING_BATCH_SIZE", "64"))

    # ----- Enterprise operations (Release 2.0 Phase 5) -----
    # Each fabric's vectors live in their own Chroma collection.
    ISOLATE_FABRIC_INDEX: bool = os.environ.get("ISOLATE_FABRIC_INDEX", "true").lower() in (
        "1", "true", "yes", "on",
    )
    # Per-fabric table stores (SQLite) and pipeline manifests.
    FABRIC_TABLES_DIR: str = os.environ.get(
        "KF_FABRIC_TABLES_DIR",
        os.path.join(_resolve_dir("KF_DATA_DIR", "data"), "fabric_tables"),
    )
    FABRIC_MANIFEST_DIR: str = os.environ.get(
        "KF_FABRIC_MANIFEST_DIR",
        os.path.join(_resolve_dir("KF_DATA_DIR", "data"), "fabric_manifests"),
    )
    # Entity-like tables get one embedded summary per row, up to this many rows per table.
    FABRIC_MAX_TEXT_CHUNKS_PER_TABLE: int = int(os.environ.get("FABRIC_MAX_TEXT_CHUNKS_PER_TABLE", "20000"))
    FABRIC_MAX_ENTITY_SUMMARIES_PER_TABLE: int = int(
        os.environ.get("FABRIC_MAX_ENTITY_SUMMARIES_PER_TABLE", "5000")
    )
    # A column is treated as a foreign key when at least this share of its
    # distinct values exist in the referenced key column.
    FABRIC_FK_MIN_OVERLAP: float = float(os.environ.get("FABRIC_FK_MIN_OVERLAP", "0.9"))
    # Text-to-SQL guard rails for analytics answered from the table store.
    FABRIC_SQL_MAX_ROWS: int = int(os.environ.get("FABRIC_SQL_MAX_ROWS", "200"))
    FABRIC_SQL_TIMEOUT_SECONDS: float = float(os.environ.get("FABRIC_SQL_TIMEOUT_SECONDS", "10"))
    # OCR scanned PDF pages when the page has almost no extractable text.
    PDF_OCR_ENABLED: bool = os.environ.get("PDF_OCR_ENABLED", "true").lower() in (
        "1", "true", "yes", "on",
    )
    PDF_OCR_MIN_TEXT_CHARS: int = int(os.environ.get("PDF_OCR_MIN_TEXT_CHARS", "40"))
    PDF_OCR_RESOLUTION: int = int(os.environ.get("PDF_OCR_RESOLUTION", "200"))
    FABRIC_CHUNK_MAX_CHARS: int = int(os.environ.get("FABRIC_CHUNK_MAX_CHARS", "1100"))

    # File Upload Configuration
    UPLOAD_DIR: str = _resolve_dir("KF_UPLOAD_DIR", "uploads")
    MAX_FILE_SIZE: int = 100 * 1024 * 1024  # 100MB
    # Comma-separated in .env (e.g. .pdf,.txt,.docx) — not a JSON list field.
    ALLOWED_EXTENSIONS_RAW: str = Field(
        default=".pdf,.txt,.docx,.xml",
        validation_alias="ALLOWED_EXTENSIONS",
    )

    @property
    def ALLOWED_EXTENSIONS(self) -> list[str]:
        return [part.strip() for part in self.ALLOWED_EXTENSIONS_RAW.split(",") if part.strip()]

    # Ontology Discovery Configuration (own uploads, not shared with Knowledge Fabric)
    ONTOLOGY_DATA_DIR: str = _resolve_dir("KF_ONTOLOGY_DATA_DIR", "ontology_data")
    ONTOLOGY_UPLOAD_DIR: str = _resolve_dir(
        "KF_ONTOLOGY_UPLOAD_DIR", os.path.join("ontology_data", "uploads")
    )
    ONTOLOGY_LLM_MODEL: str = os.environ.get("ONTOLOGY_LLM_MODEL", "gpt-4o")
    ONTOLOGY_LLM_TEMPERATURE: float = 0.2
    ONTOLOGY_MAX_RETRIES: int = 3
    # Scaling for high volume (millions of records): cap per run to avoid OOM/timeouts
    ONTOLOGY_MAX_ARTIFACTS_PER_RUN: int = 0  # 0 = no limit; set e.g. 100–500 for large catalogs
    ONTOLOGY_MAX_CHUNKS_TOTAL: int = 0  # 0 = no limit; cap total text chunks used in classification/relations
    ONTOLOGY_MAX_CHUNKS_FOR_LLM: int = 10  # max chunks sent to LLM per run (cost/latency)
    
    # Security Configuration
    SECRET_KEY: str = "your-secret-key-change-in-production"
    # Long Mongo/database fabric creates routinely exceed 30 minutes on local Mac/Docker.
    # Short expiry causes "fabric created → OK → load failed" via 401 Unauthorized.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    
    # Training Configuration
    BATCH_SIZE: int = 32
    LEARNING_RATE: float = 2e-5
    NUM_EPOCHS: int = 3
    
    # API Keys Configuration
    OPENAI_API_KEY: Optional[str] = None
    # Public OpenAI or an Azure OpenAI v1 base (…/openai/v1). The key stays in the host .env.
    OPENAI_BASE_URL: str = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    # Azure OpenAI on the VM. These names are the ones Azure resources use.
    AZURE_OPENAI_API_KEY: Optional[str] = None
    AZURE_OPENAI_ENDPOINT: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None

    # AWS Bedrock (optional — enable for enterprise AWS deployments)
    AWS_REGION: str = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
    BEDROCK_ENABLED: bool = os.environ.get("BEDROCK_ENABLED", "false").lower() in (
        "1", "true", "yes", "on",
    )
    BEDROCK_MODEL_ID: str = os.environ.get(
        "BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    )
    BEDROCK_ONTOLOGY_MODEL_ID: Optional[str] = os.environ.get("BEDROCK_ONTOLOGY_MODEL_ID")

    # LLM Provider Configuration
    DEFAULT_LLM_PROVIDER: str = os.environ.get("DEFAULT_LLM_PROVIDER", "openai")
    ONTOLOGY_LLM_PROVIDER: Optional[str] = os.environ.get("ONTOLOGY_LLM_PROVIDER")
    OPENAI_QUERY_MODEL: str = os.environ.get("OPENAI_QUERY_MODEL", "gpt-4o")
    # Test LLM /query: retrieve the full fabric by default (no tiny top_k window).
    # Phase 4: default is hybrid top-k + token budget, not retrieve-everything.
    QUERY_RETRIEVE_ALL: bool = os.environ.get("QUERY_RETRIEVE_ALL", "false").lower() in (
        "1", "true", "yes", "on",
    )
    # Soft pack limit so huge fabrics still fit model context (~200k tokens).
    # Retrieval itself is not capped; only prompt packing may truncate with a notice.
    QUERY_MAX_CONTEXT_CHARS: int = int(os.environ.get("QUERY_MAX_CONTEXT_CHARS", str(350_000)))
    # Packed evidence budget for Phase 4 hybrid answers (chars ≈ tokens * 4).
    QUERY_TOKEN_BUDGET_CHARS: int = int(os.environ.get("QUERY_TOKEN_BUDGET_CHARS", "12000"))
    QUERY_MAX_COMPLETION_TOKENS: int = int(os.environ.get("QUERY_MAX_COMPLETION_TOKENS", "4000"))
    AGENT_SESSION_TTL_HOURS: int = int(os.environ.get("AGENT_SESSION_TTL_HOURS", "24"))
    AGENT_SESSION_MAX_TURNS: int = int(os.environ.get("AGENT_SESSION_MAX_TURNS", "40"))
    AGENT_SESSION_CONTEXT_TURNS: int = int(os.environ.get("AGENT_SESSION_CONTEXT_TURNS", "8"))
    ENABLED_LLM_PROVIDERS_RAW: str = Field(
        default="openai,bedrock",
        validation_alias="ENABLED_LLM_PROVIDERS",
    )

    @property
    def ENABLED_LLM_PROVIDERS(self) -> list[str]:
        return [part.strip() for part in self.ENABLED_LLM_PROVIDERS_RAW.split(",") if part.strip()]

    def chat_api_key(self) -> str:
        """Azure key wins when this VM is pointed at Azure OpenAI."""
        return (self.AZURE_OPENAI_API_KEY or self.OPENAI_API_KEY or "").strip()

    def chat_base_url(self) -> str:
        return (self.AZURE_OPENAI_ENDPOINT or self.OPENAI_BASE_URL or "https://api.openai.com/v1").strip()

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"

settings = Settings()

# Create necessary directories
for _d in (
    settings.UPLOAD_DIR,
    settings.CHROMA_PERSIST_DIRECTORY,
    settings.ONTOLOGY_DATA_DIR,
    settings.ONTOLOGY_UPLOAD_DIR,
    settings.DATA_DIR,
    settings.MODELS_DIR,
):
    os.makedirs(_d, exist_ok=True)
