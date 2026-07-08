from fastapi import FastAPI

from app.core.config import settings


def create_app() -> FastAPI:
    app = FastAPI(
        title="Proof-of-Real-World API",
        version="0.1.0",
        docs_url="/docs" if settings.app_env == "dev" else None,
    )

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env}

    # Routers land here as modules ship (Phase 1):
    # tasks, proofs, verification, attestation, users, wallet,
    # validators, disputes, safety, notifications
    return app


app = create_app()
