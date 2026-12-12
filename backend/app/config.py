from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./socialpilot.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-this-secret-before-deployment"
    openai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    mock_publish: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
