from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    db_host: str = "127.0.0.1"
    db_port: int = 3307
    db_name: str = "superagent"
    db_user: str = "superagent"
    db_password: str = "local_password"
    log_level: str = "INFO"

settings = Settings()
