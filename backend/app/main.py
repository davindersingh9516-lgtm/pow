from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.errors import DomainError
from app.modules.attestation.router import router as attestation_router
from app.modules.disputes.router import router as disputes_router
from app.modules.notifications.router import router as notifications_router
from app.modules.proofs.router import router as proofs_router
from app.modules.safety.router import router as safety_router
from app.modules.tasks.router import router as tasks_router
from app.modules.users.router import router as users_router
from app.modules.verification.router import router as review_router
from app.modules.wallet.router import router as wallet_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Proof-of-Real-World API",
        version="0.1.0",
        docs_url="/docs" if settings.app_env == "dev" else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env}

    @app.exception_handler(DomainError)
    def domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    app.include_router(users_router)
    app.include_router(wallet_router)
    app.include_router(tasks_router)
    app.include_router(attestation_router)
    app.include_router(proofs_router)
    app.include_router(review_router)
    app.include_router(notifications_router)
    app.include_router(disputes_router)
    app.include_router(safety_router)

    # Validators module (staked review, consensus) ships in Phase 3.
    return app


app = create_app()
