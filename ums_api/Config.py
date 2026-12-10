from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

from pydantic import Field, SecretStr


class Settings(BaseSettings):
    APP_NAME: str = "UMS-API"
    APP_VERSION: Optional[str] = None  # defaults to the installed package version
    APP_DESCRIPTION: str = "LPU's UMS unofficial API"
    PORT: int = 8009
    BASE_API_V1: str = "/api/v1"
    PYTHON_ENV: Optional[str] = None
    DOCS_ENABLED: Optional[bool] = False
    LPU_LIVE_TOKEN: Optional[str] = Field(default=None, repr=False)
    REG_NO: Optional[str] = None
    PASSWORD: Optional[str] = Field(default=None, repr=False)
    FLARESOLVERR_URL: str = "http://localhost:8191/v1"
    # Encrypts the shared login store; every worker must use the same value.
    SESSION_STORE_KEY: Optional[SecretStr] = None
    # Optional: share the login store through Redis (needed when workers run on several hosts).
    REDIS_URL: Optional[SecretStr] = None
    # Otherwise SQLite: every worker on this host shares the file.
    SESSION_DB_PATH: str = "ums_sessions.db"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
