import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_env: str = "development"
    app_secret_key: str = "dev-only-change-me"
    database_url: str = "sqlite:///./tomato_live.db"
    redis_url: str = "redis://localhost:6379/0"
    payment_webhook_secret: str = "whsec_aiopen_r2_test"
    enable_eval_actors: bool = False
    offer_ttl_seconds: int = 30
    rider_offline_seconds: int = 60
    dispatch_radius_meters: int = 5000
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
