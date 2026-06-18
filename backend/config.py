from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path

# Always resolve .env relative to THIS file (config.py), not the working directory.
# This means it works no matter where you run the script from.
ENV_FILE = Path(__file__).parent / ".env"


class Settings(BaseSettings):
    # Dev.to
    devto_api_key: str = ""

    # GitHub
    github_token: str = ""

    # NewsAPI
    news_api_key: str = ""

    # Ollama (local AI)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"

    # App
    agent_interval_minutes: int = 30
    default_topic: str = "AI coding tools"

    model_config = {"env_file": str(ENV_FILE), "env_file_encoding": "utf-8"}
    # Email notifications (optional)
    email_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_to: str = ""

@lru_cache
def get_settings() -> Settings:
    return Settings()