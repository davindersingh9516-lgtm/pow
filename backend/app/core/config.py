from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    database_url: str = "postgresql+psycopg://porw:porw_dev@localhost:5432/porw"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-me-in-real-envs"


settings = Settings()
