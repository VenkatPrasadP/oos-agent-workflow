"""Application configuration loaded from environment variables and `.env`."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings object used by API, data, Azure, and MAF layers."""

    app_name: str = "OOS Agent Workflow"
    app_env: str = "local"
    data_path: Path = Path("data/OUT_OF_SERVICE_ORDERS_20260707.csv")
    data_source: str = "socrata"
    socrata_api_endpoint: str = "https://data.transportation.gov/api/v3/views/p2mt-9ige/query.json"
    socrata_app_token: str | None = None
    socrata_require_app_token: bool = False
    socrata_default_limit: int = 100

    use_azure_search: bool = False
    use_azure_openai: bool = True
    require_azure_openai: bool = False
    agent_runtime: str = "microsoft_agent_framework"
    enable_guardrails: bool = True
    enable_evaluation: bool = True
    enable_audit_log: bool = True
    log_level: str = "INFO"
    log_file_path: Path = Path("logs/app.log")

    azure_search_endpoint: str | None = None
    azure_search_index: str = "oos-orders"
    azure_search_api_key: str | None = None

    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_chat_deployment: str = "gpt-4o-mini"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    applicationinsights_connection_string: str | None = None
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:8000"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def resolved_data_path(self) -> Path:
        """Resolve relative data paths from the process working directory."""
        if self.data_path.is_absolute():
            return self.data_path
        return Path.cwd() / self.data_path

    @property
    def allowed_origin_list(self) -> list[str]:
        """Convert comma-separated CORS origins into FastAPI's expected list."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
