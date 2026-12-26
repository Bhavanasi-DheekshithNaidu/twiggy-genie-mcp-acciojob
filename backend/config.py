"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{(BASE_DIR / 'twiggy.db').as_posix()}"
    jwt_secret: str = "dev-insecure-secret-change-in-production-twiggy-genie-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 72

    confirmation_ttl_seconds: int = 600  # 10 minutes
    high_value_threshold_inr: int = 2000

    # Security / CORS (comma-separated origins, e.g. "https://twiggy-genie-web-4whp.onrender.com,http://localhost:8501")
    cors_origins: str = "http://localhost:8501,http://127.0.0.1:8501,https://twiggy-genie-web-4whp.onrender.com"

    # LLM providers (free-tier friendly)
    google_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # Dataset location
    dataset_dir: Path = BASE_DIR / "twiggy_genie_v1"

    # Delivery ETA constants
    avg_speed_kmph: float = 22.0  # city delivery rider speed
    base_pickup_minutes: int = 4

    # Simulator timing (seconds per status transition)
    order_stage_seconds: int = 20


# Default coordinates for the 6 Twiggy cities (city centre fallback)
CITY_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

ORDER_LIFECYCLE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]


@lru_cache
def get_settings() -> Settings:
    return Settings()
