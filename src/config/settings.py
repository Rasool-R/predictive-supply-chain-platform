"""Environment-driven application configuration."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000,http://localhost:8080",
        alias="CORS_ORIGINS",
    )

    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="supply_chain_db", alias="POSTGRES_DB")
    postgres_user: str = Field(default="sc_admin", alias="POSTGRES_USER")
    postgres_password: str = Field(
        default="change_me_local_dev_password", alias="POSTGRES_PASSWORD"
    )

    mlflow_tracking_uri: str = Field(
        default="sqlite:///mlruns/mlflow.db", alias="MLFLOW_TRACKING_URI"
    )
    mlflow_experiment_name: str = Field(
        default="demand_forecasting", alias="MLFLOW_EXPERIMENT_NAME"
    )

    raw_data_dir: Path = Field(default=Path("data/raw/olist"), alias="RAW_DATA_DIR")
    interim_data_dir: Path = Field(default=Path("data/interim"), alias="INTERIM_DATA_DIR")
    processed_data_dir: Path = Field(default=Path("data/processed"), alias="PROCESSED_DATA_DIR")

    @property
    def database_url(self) -> str:
        """Build SQLAlchemy 2.0 PostgreSQL connection URL using psycopg3."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
