import os
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config.path_conf import BASE_DIR, ENV_DIR


CURRENT_ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_DIR / f".env.{CURRENT_ENVIRONMENT}",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ENVIRONMENT: Literal["dev", "prod"] = "dev"
    DEBUG: bool = True
    LOGGER_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "DEBUG"

    TITLE: str = "FastapiAdmin Learning"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = "从零开发的后台管理系统"

    SERVER_HOST: str = "127.0.0.1"
    SERVER_PORT: int = 8001

    AI_PROVIDER: Literal["demo", "aliyun", "deepseek", "doubao"] = "demo"
    AI_MODEL: str = ""
    AI_API_KEY: SecretStr = SecretStr("")
    AI_BASE_URL: str = ""
    AI_TIMEOUT: float = Field(default=45.0, gt=0)
    DASHSCOPE_API_KEY: SecretStr = SecretStr("")
    AMAP_API_KEY: SecretStr = SecretStr("")
    CHAT_DB_PATH: Path = BASE_DIR / "data" / "chat.sqlite3"

    RAG_API_KEY: SecretStr = SecretStr("")
    RAG_BASE_URL: AnyHttpUrl = AnyHttpUrl("https://dashscope.aliyuncs.com/compatible-mode/v1")
    RAG_CHAT_MODEL: str = "qwen-plus"
    RAG_EMBEDDING_MODEL: str = "text-embedding-v4"
    RAG_DB_PATH: Path = BASE_DIR / "data" / "rag.sqlite3"
    RAG_TOP_K: int = Field(default=4, ge=1, le=10)
    RAG_MIN_SIMILARITY: float = Field(default=0.45, ge=0, le=1)


settings = Settings()
