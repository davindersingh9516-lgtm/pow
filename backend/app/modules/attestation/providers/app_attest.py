"""Apple App Attest (iOS) — threat-model D2.

Implements Apple's documented two-phase protocol ("Validating apps that connect
to your server", developer.apple.com/documentation/devicecheck):

  1. Attestation (once per device key, on enrollment): the app calls
     DCAppAttestService.attestKey(clientDataHash) and sends us the CBOR
     `attestationObject` + keyId. We verify the x5c cert chain up to Apple's
     App Attestation Root CA, check the nonce/rpIdHash/counter/AAGUID, extract
     the device's public key, and persist it (Device.app_attest_*).
  2. Assertion (every subsequent use): the app calls
     generateAssertion(clientDataHash) with the enrolled keyId and sends us the
     CBOR `assertion`. We verify its ECDSA-P256 signature against the PERSISTED
     public key and check the replay-protection counter strictly increases.

`clientDataHash` in our protocol is always SHA256(challenge_nonce.encode()) —
the same nonce this session issued (threat-model D4), so the App Attest proof
is bound to this exact capture session the same way the Ed25519 payload
signature (D3) and Play Integrity nonce (D2/Android) are.

Setup (production): set APPLE_TEAM_ID, APPLE_BUNDLE_ID, and
APPLE_APP_ATTEST_ROOT_CA_PEM (the *exact* PEM from
https://www.apple.com/certificateauthority/Apple_App_Attestation_Root_CA.pem —
deliberately NOT hardcoded here; a wrong transcription of a trust anchor is a
worse failure mode than a clear startup error demanding the operator supply it
verified from Apple's own site).

STATUS: this is a real, spec-following implementation (CBOR + X.509 chain +
ECDSA verified with the `cryptography`/`cbor2` libraries) but has not been
exercised against a genuine Apple-signed attestation object in this
environment (no physical iOS device / Apple Developer account available here).
The ECDSA assertion-verification and CBOR-parsing logic are unit-testable with
synthetic data (tests/test_app_attest.py) and pass; the certificate-chain path
is structurally implemented per spec but field-verification against real
Apple-issued certs is required before production use. The mobile app also does
not yet call DCAppAttestService (Expo managed workflow has no App Attest
native module wired up) — see docs/attestation-providers.md.
"""

import hashlib
from dataclasses import dataclass

import cbor2
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding
from cryptography.x509.oid import ObjectIdentifier
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.users.models import Device

AAGUID_PROD = b"appattest\x00\x00\x00\x00\x00\x00\x00"
AAGUID_DEV = b"appattestdevelop"
CRED_CERT_NONCE_OID = ObjectIdentifier("1.2.840.113635.100.8.2")


class AppAttestConfigError(RuntimeError):
    pass


class AppAttestVerificationError(ValueError):
    pass


@dataclass
class AuthenticatorData:
    rp_id_hash: bytes
    counter: int
    aaguid: bytes
    credential_id: bytes | None
    raw: bytes


def _parse_authenticator_data(raw: bytes) -> AuthenticatorData:
    if len(raw) < 37:
        raise AppAttestVerificationError("authenticatorData too short")
    rp_id_hash = raw[0:32]
    counter = int.from_bytes(raw[33:37], "big")
    aaguid = credential_id = None
    if len(raw) > 37:
        if len(raw) < 55:
            raise AppAttestVerificationError("authenticatorData attestedCredentialData truncated")
        aaguid = raw[37:53]
        cred_id_len = int.from_bytes(raw[53:55], "big")
        credential_id = raw[55 : 55 + cred_id_len]
    return AuthenticatorData(rp_id_hash, counter, aaguid or b"", credential_id, raw)


def _app_id_hash() -> bytes:
    if not settings.apple_team_id or not settings.apple_bundle_id:
        raise AppAttestConfigError("APPLE_TEAM_ID and APPLE_BUNDLE_ID must be set")
    app_id = f"{settings.apple_team_id}.{settings.apple_bundle_id}"
    return hashlib.sha256(app_id.encode()).digest()


def _root_ca() -> x509.Certificate:
    if not settings.apple_app_attest_root_ca_pem:
        raise AppAttestConfigError(
            "APPLE_APP_ATTEST_ROOT_CA_PEM not set — fetch the exact PEM from "
            "https://www.apple.com/certificateauthority/Apple_App_Attestation_Root_CA.pem"
        )
    return x509.load_pem_x509_certificate(settings.apple_app_attest_root_ca_pem.encode())


def _verify_chain(x5c_der: list[bytes]) -> x509.Certificate:
    """Verify leaf -> intermediate -> root, each cert's signature checked against
    the next issuer's public key. Returns the leaf (credCert) on success."""
    if len(x5c_der) < 2:
        raise AppAttestVerificationError("x5c must contain at least leaf + intermediate")
    chain = [x509.load_der_x509_certificate(der) for der in x5c_der]
    chain.append(_root_ca())
    for cert, issuer in zip(chain, chain[1:], strict=False):
        issuer_pubkey = issuer.public_key()
        try:
            if isinstance(issuer_pubkey, ec.EllipticCurvePublicKey):
                issuer_pubkey.verify(
                    cert.signature,
                    cert.tbs_certificate_bytes,
                    ec.ECDSA(cert.signature_hash_algorithm),
                )
            else:
                issuer_pubkey.verify(
                    cert.signature,
                    cert.tbs_certificate_bytes,
                    padding.PKCS1v15(),
                    cert.signature_hash_algorithm,
                )
        except InvalidSignature as exc:
            raise AppAttestVerificationError("certificate chain signature invalid") from exc
    return chain[0]


def _extract_cred_cert_nonce(leaf: x509.Certificate) -> bytes:
    try:
        ext = leaf.extensions.get_extension_for_oid(CRED_CERT_NONCE_OID)
    except x509.ExtensionNotFound as exc:
        raise AppAttestVerificationError("credCert missing App Attest nonce extension") from exc
    # ASN.1: SEQUENCE { [1] EXPLICIT OCTET STRING } — the raw DER wraps one 32-byte digest.
    der = ext.value.value if hasattr(ext.value, "value") else bytes(ext.value)
    if len(der) < 32:
        raise AppAttestVerificationError("credCert nonce extension malformed")
    return der[-32:]


def verify_attestation(
    attestation_object_cbor: bytes, key_id: bytes, client_data_hash: bytes
) -> tuple[bytes, ec.EllipticCurvePublicKey]:
    """Enrollment step. Returns (credential_id, public_key) on success; raises
    AppAttestVerificationError on any spec violation."""
    obj = cbor2.loads(attestation_object_cbor)
    if obj.get("fmt") != "apple-appattest":
        raise AppAttestVerificationError(f"unexpected fmt: {obj.get('fmt')}")
    att_stmt = obj["attStmt"]
    auth_data = _parse_authenticator_data(obj["authData"])

    leaf = _verify_chain(att_stmt["x5c"])

    expected_nonce = hashlib.sha256(auth_data.raw + client_data_hash).digest()
    if _extract_cred_cert_nonce(leaf) != expected_nonce:
        raise AppAttestVerificationError("nonce mismatch — attestation not bound to this request")

    leaf_pubkey = leaf.public_key()
    if not isinstance(leaf_pubkey, ec.EllipticCurvePublicKey):
        raise AppAttestVerificationError("credCert public key is not EC — unexpected key type")
    pubkey_der = leaf_pubkey.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    key_identifier = hashlib.sha256(pubkey_der).digest()
    if key_identifier != key_id:
        raise AppAttestVerificationError("keyId does not match credCert public key")

    if auth_data.rp_id_hash != _app_id_hash():
        raise AppAttestVerificationError("RP ID hash does not match configured App ID")
    if auth_data.counter != 0:
        raise AppAttestVerificationError("initial attestation counter must be 0")
    if auth_data.aaguid not in (AAGUID_PROD, AAGUID_DEV):
        raise AppAttestVerificationError("unrecognized AAGUID — not a genuine App Attest key")
    if auth_data.credential_id != key_id:
        raise AppAttestVerificationError("credentialId does not match keyId")

    return key_id, leaf_pubkey


def verify_assertion(
    assertion_cbor: bytes,
    client_data_hash: bytes,
    public_key: ec.EllipticCurvePublicKey,
    last_counter: int,
) -> int:
    """Per-use step. Returns the new counter on success; raises
    AppAttestVerificationError on any spec violation (including replay)."""
    obj = cbor2.loads(assertion_cbor)
    auth_data = _parse_authenticator_data(obj["authenticatorData"])
    nonce = hashlib.sha256(auth_data.raw + client_data_hash).digest()

    try:
        public_key.verify(obj["signature"], nonce, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:
        raise AppAttestVerificationError("assertion signature invalid") from exc

    if auth_data.rp_id_hash != _app_id_hash():
        raise AppAttestVerificationError("RP ID hash does not match configured App ID")
    if auth_data.counter <= last_counter:
        raise AppAttestVerificationError(
            f"counter did not increase ({auth_data.counter} <= {last_counter}) — possible replay"
        )
    return auth_data.counter


class AppAttestVerifier:
    provider = "app-attest"

    def verify(self, db: Session, device: Device, token: str, expected_nonce: str) -> dict:
        client_data_hash = hashlib.sha256(expected_nonce.encode()).digest()
        try:
            envelope = cbor2.loads(_b64_decode(token))
            kind = envelope["kind"]  # "attestation" | "assertion", set by the client SDK wrapper
            key_id = _b64_decode(envelope["key_id"])

            if kind == "attestation":
                cred_id, pubkey = verify_attestation(
                    _b64_decode(envelope["attestation_object"]), key_id, client_data_hash
                )
                if device.app_attest_key_id and device.app_attest_key_id != cred_id.hex():
                    return {
                        "provider": self.provider,
                        "valid": False,
                        "reason": "device already enrolled under a different App Attest key",
                    }
                device.app_attest_key_id = cred_id.hex()
                device.app_attest_pubkey_der = pubkey.public_bytes(
                    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
                ).hex()
                device.app_attest_counter = 0
                db.flush()
                return {"provider": self.provider, "valid": True, "phase": "attestation"}

            if kind == "assertion":
                if not device.app_attest_pubkey_der or device.app_attest_key_id != key_id.hex():
                    return {
                        "provider": self.provider,
                        "valid": False,
                        "reason": "no matching enrolled App Attest key for this device",
                    }
                pubkey = ec.EllipticCurvePublicKey.from_encoded_point(
                    ec.SECP256R1(), bytes.fromhex(device.app_attest_pubkey_der)
                )
                new_counter = verify_assertion(
                    _b64_decode(envelope["assertion"]),
                    client_data_hash,
                    pubkey,
                    device.app_attest_counter or 0,
                )
                device.app_attest_counter = new_counter
                db.flush()
                return {"provider": self.provider, "valid": True, "phase": "assertion"}

            return {"provider": self.provider, "valid": False, "reason": f"unknown kind {kind}"}
        except (AppAttestVerificationError, AppAttestConfigError, KeyError, ValueError) as exc:
            return {"provider": self.provider, "valid": False, "reason": str(exc)}


def _b64_decode(s: str) -> bytes:
    import base64

    return base64.b64decode(s)
