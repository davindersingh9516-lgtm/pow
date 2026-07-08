from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    # dev-stub | play-integrity | app-attest (real providers land Phase 1 tail)
    attestation_provider: str = "dev-stub"
    database_url: str = "postgresql+psycopg://porw:porw_dev@localhost:5434/porw"
    redis_url: str = "redis://localhost:6380/0"
    secret_key: str = "change-me-in-real-envs"


settings = Settings()
