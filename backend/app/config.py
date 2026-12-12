from datetime import date

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables (or a .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://postgres:postgres@localhost:5432/eudr"

    # EUDR cut-off: land must not have been deforested after 31 December 2020.
    eudr_cutoff_date: date = date(2020, 12, 31)

    # Overlaps at or below this size are sent to manual review instead of being flagged.
    # Small slivers are usually boundary noise between datasets of different resolutions.
    review_tolerance_ha: float = 0.1

    # Origins allowed to call the API from a browser (the web app).
    cors_origins: list[str] = ["http://localhost:3000"]

    max_upload_mb: int = 20
    max_features: int = 5000


settings = Settings()
