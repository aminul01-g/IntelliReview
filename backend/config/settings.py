from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "IntelliReview"
    APP_ENV: str = "development"
    APP_URL: str = "http://localhost:7860"
    API_PREFIX: str = "/api/v1"

    # Database (SQLite default for HF Spaces; override with PostgreSQL for production)
    DATABASE_URL: str = "sqlite+aiosqlite:///./intellireview.db"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 5

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Security
    # SECRET_KEY has no default: the app refuses to start without one.
    # Generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"
    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_HOURS: int = 24
    REFRESH_TOKEN_EXPIRY_DAYS: int = 7
    PASSWORD_MIN_LENGTH: int = 8

    @field_validator("SECRET_KEY")
    @classmethod
    def _reject_placeholder_secret(cls, value: str) -> str:
        if not value or len(value) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        lowered = value.lower()
        forbidden_fragments = (
            "change-in-production",
            "change-me",
            "insecure",
            "placeholder",
            "your-secret",
            "your-super-secret",
        )
        if any(fragment in lowered for fragment in forbidden_fragments):
            raise ValueError("SECRET_KEY must not be a placeholder value")
        if lowered in {"secret", "default", "password"}:
            raise ValueError("SECRET_KEY must not be a placeholder value")
        return value

    # GitHub OAuth
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    GITHUB_WEBHOOK_SECRET: str | None = None

    # Google AI (Gemini)
    GOOGLE_API_KEY: str | None = None
    GOOGLE_MODEL_NAME: str = "gemini-pro"

    # Groq AI
    GROQ_API_KEY: str | None = None
    GROQ_MODEL_NAME: str = "openai/gpt-oss-120b"

    # Hugging Face
    HUGGINGFACE_API_KEY: str | None = None
    HUGGINGFACE_MODEL_NAME: str = "Qwen/Qwen2.5-Coder-7B-Instruct"

    # MongoDB (Optional)
    MONGODB_URL: str | None = None
    MONGODB_DB_NAME: str = "intellireview_logs"

    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_MINUTES: int = 60

    # Celery
    CELERY_TASK_TIME_LIMIT: int = 300
    CELERY_TASK_SOFT_TIME_LIMIT: int = 240
    CELERY_WORKER_CONCURRENCY: int = 4

    # Code Analysis Limits
    MAX_FILE_SIZE_LINES: int = 10000
    MAX_FILE_SIZE_BYTES: int = 1048576

    # LLM Provider
    LLM_PROVIDER: str = "groq"  # Default to Groq
    # Optional dedicated encryption secret for user-stored LLM API keys.
    # Falls back to SECRET_KEY when unset (see backend/api/llm_crypto.py).
    LLM_CONFIG_ENCRYPTION_KEY: str | None = None
    HUGGINGFACE_PATTERN_MODEL: str = "Qwen/Qwen2.5-Coder-7B-Instruct"

    # CORS Whitelist
    CORS_ORIGINS: list[str] = ["*"]

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_OUTPUT: str = "stdout"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
