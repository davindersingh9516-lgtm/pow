"""Red-team catch-rate harness (threat-model D9, proof-spec §6).

Drives the live app in-process against a throwaway DB, runs each scripted attack
class N times plus an honest control, and writes a catch-rate report. The report's
numbers lead the pitch deck (blueprint §5, §11) — this is a product artifact, not QA.

Usage (backend/, venv active, Postgres up):
    python -m app.scripts.redteam_report --rounds 25 --out ../pitch/catch-rate.md
"""

import argparse
import base64
import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core import models_registry  # noqa: F401
from app.core.config import settings
from app.core.db import Base, get_db
from app.main import app
from app.modules.attestation.crypto import compute_payload_hash

TASK_LAT, TASK_LNG = 19.0760, 72.8777  # Mumbai test store
REPORT_DB = "porw_redteam"


# --- attack + control builders ------------------------------------------------
# Each returns the /proof request body for a given (session, signing key). An
# attack is "caught" when the API rejects it (>=400); the honest control must pass.


def _sha() -> str:
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()


def _keypair() -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pub = base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode()
    return priv, pub


def _upload(client: TestClient, worker: dict) -> dict:
    """Real upload via POST /v1/media/upload — submit_proof now requires the claimed
    sha256 to actually exist in storage (threat-model D5/D9 fix), so a fabricated
    hash with no bytes behind it is no longer sufficient to build a submission."""
    resp = client.post(
        "/v1/media/upload",
        json={"kind": "photo", "data_b64": base64.b64encode(uuid.uuid4().bytes).decode()},
        headers={"X-User-Id": worker["id"]},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _body(
    client: TestClient,
    worker: dict,
    session: dict,
    priv: Ed25519PrivateKey,
    *,
    lat: float = TASK_LAT,
    lng: float = TASK_LNG,
    token_nonce: str | None = None,
    token_integrity: str = "pass",
    sign_key: Ed25519PrivateKey | None = None,
    body_lat: float | None = None,
    reuse_sha256: str | None = None,
) -> dict:
    captured_at = datetime.now(UTC).replace(microsecond=0)
    if reuse_sha256 is not None:
        media_sha = reuse_sha256
        # storage_key is ignored server-side (derived from sha256) — just needs to
        # satisfy the schema's min_length, see proofs/schemas.py MediaIn.
        media = [{"kind": "photo", "storage_key": "reused", "sha256": media_sha,
                  "phash": media_sha[:16]}]
    else:
        up = _upload(client, worker)
        media_sha = up["sha256"]
        media = [{"kind": "photo", "storage_key": up["storage_key"], "sha256": media_sha,
                  "phash": media_sha[:16]}]
    payload_hash = compute_payload_hash(
        session["challenge_nonce"], captured_at, lat, lng, [media_sha]
    )
    signature = base64.b64encode(
        (sign_key or priv).sign(payload_hash.encode("ascii"))
    ).decode()
    token = json.dumps(
        {
            "provider": "dev-stub",
            "nonce": token_nonce if token_nonce is not None else session["challenge_nonce"],
            "integrity": token_integrity,
        }
    )
    return {
        "capture_session_id": session["id"],
        "attestation_token": token,
        "lat": body_lat if body_lat is not None else lat,
        "lng": lng,
        "captured_at": captured_at.isoformat(),
        "payload_hash": payload_hash,
        "payload_signature": signature,
        "media": media,
    }


@dataclass
class AttackClass:
    key: str
    label: str
    threat: str
    # Builds the submission; may reuse `state` to carry cross-round artifacts.
    build: Callable[[TestClient, dict, dict, Ed25519PrivateKey, dict], dict]
    # "reject": defense must hard-reject (>=400) — protocol violations (D2/D3).
    # "flag": defense must accept-but-flag for human review (ai_checks.all_passed
    # is False) — judgment calls that must NOT auto-reject, so honest workers
    # near a false positive aren't punished (proof-spec.md §4 row 6).
    catch_mode: str = "reject"
    caught: int = 0
    total: int = 0
    notes: list[str] = field(default_factory=list)


def honest(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
           _s: dict) -> dict:
    return _body(client, worker, session, priv)


def genai_or_gallery(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
                      state: dict) -> dict:
    # Reuse a previously-accepted media hash — stands in for pre-generated/replayed
    # imagery (a fresh genAI photo would still need a valid attested session, T1→T2/T4).
    return _body(client, worker, session, priv, reuse_sha256=state.get("known_media"))


def rooted_device(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
                   _s: dict) -> dict:
    return _body(client, worker, session, priv, token_integrity="fail")


def wrong_nonce_token(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
                      _s: dict) -> dict:
    return _body(client, worker, session, priv, token_nonce=_sha()[:32])


def gps_spoof_after_sign(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
                          _s: dict) -> dict:
    # Sign for the true far-away spot, claim the geofence in the body.
    return _body(client, worker, session, priv, lat=28.6139, lng=77.2090, body_lat=TASK_LAT)


def wrong_key_signature(client: TestClient, worker: dict, session: dict, priv: Ed25519PrivateKey,
                         _s: dict) -> dict:
    attacker, _ = _keypair()
    return _body(client, worker, session, priv, sign_key=attacker)


ATTACKS: list[AttackClass] = [
    AttackClass("genai_replay", "GenAI / replayed imagery", "T1/T4", genai_or_gallery,
                catch_mode="flag"),
    AttackClass("rooted_device", "Rooted / emulated device", "T2", rooted_device),
    AttackClass("wrong_nonce", "Token bound to wrong nonce", "T2", wrong_nonce_token),
    AttackClass("gps_spoof", "GPS tampered after signing", "T3", gps_spoof_after_sign),
    AttackClass("wrong_key", "Signature by wrong key", "T3/T6", wrong_key_signature),
]


# --- harness ------------------------------------------------------------------


def _engine():
    admin = create_engine(settings.database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("select 1 from pg_database where datname = :n"), {"n": REPORT_DB}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{REPORT_DB}"'))
    admin.dispose()
    url = settings.database_url.rsplit("/", 1)[0] + "/" + REPORT_DB
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return engine


def _client(engine) -> TestClient:
    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _override():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    return TestClient(app)


def _new_user(client: TestClient, role: str) -> dict:
    return client.post(
        "/v1/users", json={"role": role, "display_name": f"rt-{role}"}
    ).json()


def _claimed_task(client: TestClient, poster: dict, worker: dict) -> dict:
    ph = {"X-User-Id": poster["id"]}
    client.post("/v1/wallet/deposit", json={"amount_cents": 100_000}, headers=ph)
    task = client.post(
        "/v1/tasks",
        json={"title": "Red-team shelf audit", "category": "retail_audit",
              "lat": TASK_LAT, "lng": TASK_LNG, "price_cents": 300},
        headers=ph,
    ).json()
    client.post(f"/v1/tasks/{task['id']}/publish", headers=ph)
    client.post(f"/v1/tasks/{task['id']}/claim", headers={"X-User-Id": worker["id"]})
    return task


def _open_session(client: TestClient, task: dict, worker: dict, pub: str, fp: str) -> dict:
    return client.post(
        f"/v1/tasks/{task['id']}/capture-session",
        json={"device_fingerprint": fp, "device_platform": "android", "device_pubkey": pub},
        headers={"X-User-Id": worker["id"]},
    ).json()


def run(rounds: int) -> tuple[int, int, dict]:
    engine = _engine()
    client = _client(engine)
    poster = _new_user(client, "poster")

    control = AttackClass("honest", "Honest capture (control)", "—", honest)
    state: dict = {}

    # One accepted honest proof first, so replay attacks have real known media to reuse.
    worker0 = _new_user(client, "worker")
    task0 = _claimed_task(client, poster, worker0)
    priv0, pub0 = _keypair()
    sess0 = _open_session(client, task0, worker0, pub0, _sha())
    seed_body = _body(client, worker0, sess0, priv0)
    if client.post(
        f"/v1/tasks/{task0['id']}/proof", json=seed_body, headers={"X-User-Id": worker0["id"]}
    ).status_code == 201:
        state["known_media"] = seed_body["media"][0]["sha256"]

    for cls in [control, *ATTACKS]:
        for _ in range(rounds):
            worker = _new_user(client, "worker")
            task = _claimed_task(client, poster, worker)
            priv, pub = _keypair()
            sess = _open_session(client, task, worker, pub, _sha())
            body = cls.build(client, worker, sess, priv, state)
            resp = client.post(
                f"/v1/tasks/{task['id']}/proof", json=body,
                headers={"X-User-Id": worker["id"]},
            )
            cls.total += 1
            if cls.key == "honest":
                if resp.status_code != 201:
                    cls.notes.append(
                        f"FALSE-POSITIVE: honest capture rejected ({resp.status_code})"
                    )
                elif resp.json().get("ai_checks", {}).get("all_passed") is not True:
                    cls.notes.append("FALSE-POSITIVE: honest capture flagged by checks")
            elif cls.catch_mode == "reject":
                if resp.status_code >= 400:
                    cls.caught += 1
                else:
                    cls.notes.append(f"MISSED: accepted outright with {resp.status_code}")
            else:  # catch_mode == "flag": accepted-but-flagged (never hard-rejected)
                if resp.status_code >= 400:
                    cls.notes.append(f"UNEXPECTED: hard-rejected with {resp.status_code}")
                    cls.caught += 1  # still a catch, just stricter than the spec requires
                elif resp.json().get("ai_checks", {}).get("all_passed") is False:
                    cls.caught += 1
                else:
                    cls.notes.append("MISSED: accepted with no flag raised")

    app.dependency_overrides.clear()
    caught = sum(c.caught for c in ATTACKS)
    total = sum(c.total for c in ATTACKS)
    return caught, total, {"control": control, "attacks": ATTACKS}


def render(caught: int, total: int, detail: dict, rounds: int) -> str:
    control: AttackClass = detail["control"]
    attacks: list[AttackClass] = detail["attacks"]
    rate = (caught / total * 100) if total else 0.0
    control_pass = control.total - len(control.notes)

    lines = [
        "# PoRW red-team catch-rate",
        "",
        f"Generated by `app.scripts.redteam_report` — {rounds} rounds per class, "
        f"attestation provider `{settings.attestation_provider}`.",
        "Attack classes and defenses: `docs/threat-model.md`, `docs/proof-spec.md`.",
        "",
        "## Headline",
        "",
        f"- Overall catch-rate: {caught}/{total} = {rate:.1f}%",
        f"- Honest-capture pass-rate (no false positives): {control_pass}/{control.total}",
        f"- Phase-1 exit gate (blueprint §10): >95% on scripted attacks — "
        f"{'MET' if rate > 95 else 'NOT MET'}",
        "",
        "## Per attack class",
        "",
        "| Attack | Threat | Defense | Caught | Rate |",
        "|---|---|---|---|---|",
    ]
    mode_label = {"reject": "hard reject", "flag": "flag for review"}
    for c in attacks:
        r = (c.caught / c.total * 100) if c.total else 0.0
        mode = mode_label[c.catch_mode]
        lines.append(f"| {c.label} | {c.threat} | {mode} | {c.caught}/{c.total} | {r:.0f}% |")

    misses = [(c.label, n) for c in [control, *attacks] for n in c.notes]
    lines += ["", "## Anomalies", ""]
    if not misses:
        lines.append("- None — every attack caught, every honest capture accepted cleanly.")
    lines += [f"- {label}: {note}" for label, note in misses]
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=25)
    parser.add_argument("--out", type=str, default=None, help="write markdown here")
    args = parser.parse_args()

    if settings.app_env != "dev":
        raise SystemExit("redteam_report runs against the dev stub only (app_env must be dev)")

    caught, total, detail = run(args.rounds)
    report = render(caught, total, detail, args.rounds)
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\n[written to {args.out}]")


if __name__ == "__main__":
    main()
