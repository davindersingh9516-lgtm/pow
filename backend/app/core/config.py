from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    # dev-stub | play-integrity | app-attest (real providers land Phase 1 tail)
    attestation_provider: str = "dev-stub"
    # Dashboard dev servers; JSON list via CORS_ORIGINS env in real envs.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    database_url: str = "postgresql+psycopg://porw:porw_dev@localhost:5434/porw"
    redis_url: str = "redis://localhost:6380/0"
    secret_key: str = "change-me-in-real-envs"


settings = Settings()
