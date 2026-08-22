from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    app_name: str = "Industry Intelligence Assistant API"
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/industry_assistant"
    redis_url: str = "redis://localhost:6379/0"
    task_runner: str = "sync"
    storage_dir: str = "storage"
    celery_broker_url: str = Field(default="redis://localhost:6379/0", alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(default="redis://localhost:6379/0", alias="CELERY_RESULT_BACKEND")
    bailian_api_key: str = Field(default="", alias="BAILIAN_API_KEY")
    bailian_base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", alias="BAILIAN_BASE_URL")
    bailian_qwen_model: str = Field(default="qwen3.7-plus", alias="BAILIAN_QWEN_MODEL")
    bailian_deepseek_model: str = Field(default="deepseek-v4-pro", alias="BAILIAN_DEEPSEEK_MODEL")
    bocha_api_key: str = Field(default="", alias="BOCHA_API_KEY")
    bocha_base_url: str = Field(default="https://api.bochaai.com/v1", alias="BOCHA_BASE_URL")
    bocha_search_timeout_seconds: float = Field(default=15.0, alias="BOCHA_SEARCH_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(env_file=BACKEND_ENV_FILE, extra="ignore", populate_by_name=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
