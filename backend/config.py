from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Smart Air Purification"
    app_env: str = "development"
    database_url: str = "sqlite:///./smart_air.db"
    jwt_secret: str = "change-this-development-secret-with-at-least-32-characters"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 480
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    device_api_key: str = "change-this-device-key"
    simulation_mode: bool = True
    initial_admin_email: str = "admin@smartair.local"
    initial_admin_password: str = "admin123"


settings = Settings()
