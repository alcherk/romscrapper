"""Configuration management using pydantic-settings."""

from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ScreenScraper API credentials
    screenscraper_dev_id: str = Field(default="", description="ScreenScraper developer ID")
    screenscraper_dev_password: str = Field(
        default="", description="ScreenScraper developer password"
    )
    screenscraper_soft_name: str = Field(
        default="romscrape", description="Software name for ScreenScraper API"
    )
    screenscraper_username: Optional[str] = Field(
        default=None, description="Optional ScreenScraper user account username"
    )
    screenscraper_password: Optional[str] = Field(
        default=None, description="Optional ScreenScraper user account password"
    )

    # Rate limiting and concurrency
    romscrape_rps: float = Field(
        default=2.0, description="Requests per second limit", ge=0.1, le=100.0
    )
    romscrape_max_concurrency: int = Field(
        default=8, description="Max concurrent downloads", ge=1, le=50
    )

    # Default preferences
    romscrape_regions: str = Field(
        default="us,eu,jp", description="Comma-separated region priority list"
    )
    romscrape_languages: str = Field(
        default="en,fr,jp", description="Comma-separated language priority list"
    )

    # Database location
    romscrape_cache_db: str = Field(
        default=".romscrape_cache.db", description="SQLite cache database path"
    )

    @property
    def region_priority(self) -> list[str]:
        """Parse region priority list."""
        return [r.strip().lower() for r in self.romscrape_regions.split(",") if r.strip()]

    @property
    def language_priority(self) -> list[str]:
        """Parse language priority list."""
        return [lang.strip().lower() for lang in self.romscrape_languages.split(",") if lang.strip()]

    def validate_screenscraper(self) -> bool:
        """Check if ScreenScraper credentials are configured."""
        return bool(
            self.screenscraper_dev_id
            and self.screenscraper_dev_password
            and self.screenscraper_soft_name
        )


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings() -> Settings:
    """Force reload settings (useful for testing)."""
    global _settings
    _settings = Settings()
    return _settings
