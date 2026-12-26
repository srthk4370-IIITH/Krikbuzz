"""Every setting, read once from the environment or .env. The list is in .env.example.

Use it anywhere:  from app.config import settings
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"  # the repo root


class Settings(BaseSettings):
    # extra="ignore": names in .env that aren't listed here are not an error
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    # A field's name is the .env name in lowercase. With no default, it is required.
    role: str = "all"  # api, simulator, worker, all

    backend_id: str = "local"  # unique per backend container
    log_level: str = "INFO"

    # Database and Redis
    database_url: str
    db_pool_max: int = 4
    redis_url: str = ""  # empty means the in-memory bus

    # How our own processes reach each other
    internal_key: str
    ingest_url: str = "http://127.0.0.1:8000"
    simulator_control_url: str = "http://127.0.0.1:8100"

    # Match
    ball_interval_seconds: float = 2.5
    replay_window: int = 1500  # balls kept in memory, about one hour

    # AI
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_voice_model: str = "gpt-4o-mini-tts"
    ai_commentary: bool = False

    # Login
    firebase_credentials_json: str = ""
    firebase_web_api_key: str = ""
    admin_email: str = ""
    admin_password: str = ""

    # Push alerts
    vapid_public_key: str = ""
    vapid_private_key: str = ""


settings = Settings()
