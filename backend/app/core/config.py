from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"

    # "dev-stub" (local/CI only) or "live" (real Play Integrity / App Attest,
    # selected per-device by platform — see modules/attestation/verifier.py).
    attestation_provider: str = "dev-stub"

    # Play Integrity (Android) — Google Cloud service account with the
    # playintegrity API enabled, scoped to this exact package name.
    google_play_package_name: str | None = None
    google_service_account_json_path: str | None = None
    # Minimum acceptable Play Integrity device verdict for a proof to pass D2.
    # MEETS_STRONG_INTEGRITY is the blueprint's stated bar (hardware-backed).
    play_integrity_min_verdict: str = "MEETS_STRONG_INTEGRITY"

    # App Attest (iOS) — from the Apple Developer account / app's entitlements.
    apple_team_id: str | None = None
    apple_bundle_id: str | None = None
    # Exact PEM from https://www.apple.com/certificateauthority/Apple_App_Attestation_Root_CA.pem
    # — deliberately not hardcoded; fetch and verify from Apple's own site.
    apple_app_attest_root_ca_pem: str | None = None

    # Dashboard dev servers; JSON list via CORS_ORIGINS env in real envs.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    database_url: str = "postgresql+psycopg://porw:porw_dev@localhost:5434/porw"
    redis_url: str = "redis://localhost:6380/0"
    secret_key: str = "change-me-in-real-envs"

    # Media storage (threat-model D5 needs real bytes to inspect — see
    # modules/proofs/storage.py). Local disk in dev; swap for S3 in production.
    media_storage_root: str = "./uploads"
    media_max_bytes: int = 15 * 1024 * 1024  # 15MB — generous for a single photo/short clip

    # D5 AI pre-checks: genAI-image detection + vision-LLM task-match, one call.
    vision_check_provider: str = "dev-stub"  # dev-stub | anthropic
    anthropic_api_key: str | None = None
    # Verify against https://docs.anthropic.com/en/docs/about-claude/models before
    # relying on this in production — pin an exact, current model id there.
    anthropic_vision_model: str = "claude-sonnet-4-5-20250929"

    # D5 sensor cross-check substitute: GPS-history impossible-travel detection
    # (threat-model.md T3) — true cell/Wi-Fi cross-checks need native mobile
    # modules Expo's managed workflow doesn't expose; this needs no new deps.
    max_plausible_travel_kmh: float = 200.0

    # KYC (identity, gates first withdrawal — threat-model D8) and payout velocity.
    kyc_provider: str = "dev-stub"  # dev-stub | manual-review (real vendor: Phase 2)
    withdrawal_min_cents: int = 100
    withdrawal_max_count_per_24h: int = 3
    withdrawal_max_cents_per_24h: int = 50_000
    # Newly-released escrow is not withdrawable until this many hours after
    # release, matching the poster dispute window (docs/payout-rails.md).
    payout_hold_hours: int = 72


settings = Settings()
