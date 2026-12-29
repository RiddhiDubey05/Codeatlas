from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    database_path: str = "./codeatlas.db"
    frontend_origin: str = "http://localhost:5173"
    # Bounded, but large enough for normal public repositories such as FastAPI.
    max_download_bytes: int = 75 * 1024 * 1024
    max_extracted_bytes: int = 200 * 1024 * 1024
    max_file_count: int = 15000
    max_tree_entries: int = 50000
    max_source_files: int = 50
    max_file_bytes: int = 150000
    max_analysis_seconds: int = 45
    model_max_chars: int = 32000

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

