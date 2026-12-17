"""Settings of the API that are not shared. Sign-in and Core are configured by the ``CORE_*`` variables and the
database by ``DATABASE_URL`` (see ``jaryan_common``)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")

    APP_NAME: str = "Jaryan API"
    APP_VERSION: str = "0.1.0"
    HOST: str = "0.0.0.0"  # noqa: S104 - it runs in a container
    PORT: int = 9310
    ROOT_PATH: str = ""
    PUBLIC_API_URL: str = "http://localhost:9310"
    PUBLIC_WEB_URL: str = "http://localhost:3310"
    ALLOWED_ORIGINS: list[str] = Field(default=["http://localhost:3310"])

    OPENSEARCH_URL: str = ""  # empty: search runs on PostgreSQL
    KAFKA_BOOTSTRAP: str = ""  # empty: events wait in the outbox and none are consumed
    KAFKA_GROUP_ID: str = "jaryan-api"
    MCP_ALLOWED_HOSTS: list[str] = Field(default_factory=list)  # besides the host of PUBLIC_API_URL


settings = Settings()
