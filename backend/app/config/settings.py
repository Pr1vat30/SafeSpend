"""Application settings, loaded from environment variables and an optional `.env` file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_NAME: str = "SafeSpend API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Database (async SQLAlchemy URL, asyncpg driver)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5433/safespend"
    DATABASE_ECHO: bool = False

    # Authentication (RNF_SE_1, RNF_SE_4): set JWT_SECRET_KEY in .env outside development
    JWT_SECRET_KEY: str = "dev-only-insecure-jwt-key-change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # OCR (RF_TRA_5, SDD 4.3): a field is prefilled only if the mean Tesseract confidence of its
    # words reaches this threshold (0-100)
    OCR_MIN_CONFIDENCE: float = 60.0

    # Forecast of variable expenses (RF_PRE_1, Strategy Pattern): algorithm used by ForecastEngine
    FORECAST_STRATEGY: str = "percentile"

    # AI assistant (RF_PRE_5): GEMINI_API_KEY only in .env (RNF_SE_4); empty → standard reply
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_THINKING_LEVEL: str = "minimal"  # empty → model default; low reasoning keeps RNF_PR_2
    GEMINI_TIMEOUT_SECONDS: float = 10.0  # RNF_AF_4


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
