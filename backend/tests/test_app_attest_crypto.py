"""Unit tests for the App Attest CBOR/chain/ECDSA logic (threat-model D2), using a
SELF-SIGNED synthetic root — not Apple's real root CA, since we don't hold
Apple's private key and can't mint certs that chain to it. This proves the
verification LOGIC is correct (valid chain -> accept, tampered/wrong data ->
reject); it does NOT prove correctness against genuine Apple-issued
certificates, which needs a real device + Apple Developer account (see
providers/app_attest.py's module docstring).
"""

import hashlib
from datetime import UTC, datetime, timedelta

import cbor2
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from app.core.config import settings
from app.modules.attestation.providers.app_attest import (
    AAGUID_DEV,
    CRED_CERT_NONCE_OID,
    AppAttestVerificationError,
    verify_assertion,
    verify_attestation,
)

TEAM_ID = "ABCDE12345"
BUNDLE_ID = "com.porw.worker"


@pytest.fixture(autouse=True)
def _configure(monkeypatch: pytest.MonkeyPatch):
    root_key, root_cert = _make_ca("PoRW Test Root", None, None)
    monkeypatch.setattr(settings, "apple_team_id", TEAM_ID)
    monkeypatch.setattr(settings, "apple_bundle_id", BUNDLE_ID)
    monkeypatch.setattr(
        settings, "apple_app_attest_root_ca_pem", _pem(root_cert).decode()
    )
    yield root_key, root_cert


def _pem(cert: x509.Certificate) -> bytes:
    from cryptography.hazmat.primitives import serialization

    return cert.public_bytes(serialization.Encoding.PEM)


def _make_ca(
    cn: str, issuer_key: ec.EllipticCurvePrivateKey | None, issuer_cert: x509.Certificate | None
) -> tuple[ec.EllipticCurvePrivateKey, x509.Certificate]:
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    signer_key = issuer_key or key
    issuer_name = issuer_cert.subject if issuer_cert else subject
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC) - timedelta(days=1))
        .not_valid_after(datetime.now(UTC) + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
    )
    cert = builder.sign(signer_key, hashes.SHA256())
    return key, cert


def _auth_data(rp_id_hash: bytes, counter: int, credential_id: bytes | None = None) -> bytes:
    data = rp_id_hash + b"\x00" + counter.to_bytes(4, "big")
    if credential_id is not None:
        data += AAGUID_DEV + len(credential_id).to_bytes(2, "big") + credential_id
    return data


def _app_id_hash() -> bytes:
    return hashlib.sha256(f"{TEAM_ID}.{BUNDLE_ID}".encode()).digest()


def _issue_leaf_cred_cert(
    intermediate_key: ec.EllipticCurvePrivateKey,
    intermediate_cert: x509.Certificate,
    leaf_key: ec.EllipticCurvePrivateKey,
    nonce: bytes,
) -> x509.Certificate:
    builder = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "App Attestation")]))
        .issuer_name(intermediate_cert.subject)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC) - timedelta(days=1))
        .not_valid_after(datetime.now(UTC) + timedelta(days=365))
        .add_extension(
            x509.UnrecognizedExtension(CRED_CERT_NONCE_OID, nonce), critical=False
        )
    )
    return builder.sign(intermediate_key, hashes.SHA256())


def _build_valid_attestation(root_key, root_cert, client_data_hash: bytes):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    intermediate_key, intermediate_cert = _make_ca("PoRW Test Intermediate", root_key, root_cert)
    leaf_key = ec.generate_private_key(ec.SECP256R1())
    key_id = hashlib.sha256(
        leaf_key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    ).digest()
    auth_data = _auth_data(_app_id_hash(), 0, credential_id=key_id)
    nonce = hashlib.sha256(auth_data + client_data_hash).digest()
    leaf_cert = _issue_leaf_cred_cert(intermediate_key, intermediate_cert, leaf_key, nonce)

    attestation_object = cbor2.dumps(
        {
            "fmt": "apple-appattest",
            "attStmt": {
                "x5c": [
                    leaf_cert.public_bytes(Encoding.DER),
                    intermediate_cert.public_bytes(Encoding.DER),
                ],
                "receipt": b"",
            },
            "authData": auth_data,
        }
    )
    return attestation_object, key_id, leaf_key


def test_valid_attestation_verifies(_configure) -> None:
    root_key, root_cert = _configure
    client_data_hash = hashlib.sha256(b"session-nonce-abc").digest()
    attestation_object, key_id, leaf_key = _build_valid_attestation(
        root_key, root_cert, client_data_hash
    )
    cred_id, pubkey = verify_attestation(attestation_object, key_id, client_data_hash)
    assert cred_id == key_id
    assert pubkey.public_numbers() == leaf_key.public_key().public_numbers()


def test_attestation_rejects_wrong_client_data(_configure) -> None:
    root_key, root_cert = _configure
    real_hash = hashlib.sha256(b"session-nonce-abc").digest()
    attestation_object, key_id, _leaf_key = _build_valid_attestation(root_key, root_cert, real_hash)
    wrong_hash = hashlib.sha256(b"different-nonce").digest()
    with pytest.raises(AppAttestVerificationError, match="nonce mismatch"):
        verify_attestation(attestation_object, key_id, wrong_hash)


def test_attestation_rejects_chain_not_rooted_in_configured_ca(_configure) -> None:
    _root_key, _root_cert = _configure
    other_root_key, other_root_cert = _make_ca("Attacker Root", None, None)
    client_data_hash = hashlib.sha256(b"x").digest()
    attestation_object, key_id, _leaf_key = _build_valid_attestation(
        other_root_key, other_root_cert, client_data_hash
    )
    # Attestation was built against a DIFFERENT root than the one configured as trusted.
    with pytest.raises(AppAttestVerificationError, match="chain signature invalid"):
        verify_attestation(attestation_object, key_id, client_data_hash)


def test_attestation_rejects_wrong_app_id(_configure, monkeypatch) -> None:
    root_key, root_cert = _configure
    client_data_hash = hashlib.sha256(b"x").digest()
    attestation_object, key_id, _leaf_key = _build_valid_attestation(
        root_key, root_cert, client_data_hash
    )
    monkeypatch.setattr(settings, "apple_bundle_id", "com.someone.else")
    with pytest.raises(AppAttestVerificationError, match="RP ID hash"):
        verify_attestation(attestation_object, key_id, client_data_hash)


def test_assertion_verifies_with_enrolled_key(_configure) -> None:
    root_key, root_cert = _configure
    client_data_hash = hashlib.sha256(b"session-1").digest()
    attestation_object, key_id, leaf_key = _build_valid_attestation(
        root_key, root_cert, client_data_hash
    )
    _cred_id, pubkey = verify_attestation(attestation_object, key_id, client_data_hash)

    assertion_client_data_hash = hashlib.sha256(b"session-2-nonce").digest()
    auth_data = _auth_data(_app_id_hash(), 1)
    nonce = hashlib.sha256(auth_data + assertion_client_data_hash).digest()
    signature = leaf_key.sign(nonce, ec.ECDSA(hashes.SHA256()))
    assertion = cbor2.dumps({"signature": signature, "authenticatorData": auth_data})

    new_counter = verify_assertion(assertion, assertion_client_data_hash, pubkey, last_counter=0)
    assert new_counter == 1


def test_assertion_rejects_replay(_configure) -> None:
    root_key, root_cert = _configure
    client_data_hash = hashlib.sha256(b"session-1").digest()
    attestation_object, key_id, leaf_key = _build_valid_attestation(
        root_key, root_cert, client_data_hash
    )
    _cred_id, pubkey = verify_attestation(attestation_object, key_id, client_data_hash)

    assertion_hash = hashlib.sha256(b"session-2").digest()
    auth_data = _auth_data(_app_id_hash(), 5)
    nonce = hashlib.sha256(auth_data + assertion_hash).digest()
    signature = leaf_key.sign(nonce, ec.ECDSA(hashes.SHA256()))
    assertion = cbor2.dumps({"signature": signature, "authenticatorData": auth_data})

    # last_counter already >= this assertion's counter -> replay.
    with pytest.raises(AppAttestVerificationError, match="counter did not increase"):
        verify_assertion(assertion, assertion_hash, pubkey, last_counter=5)


def test_assertion_rejects_wrong_signature(_configure) -> None:
    root_key, root_cert = _configure
    client_data_hash = hashlib.sha256(b"session-1").digest()
    attestation_object, key_id, _leaf_key = _build_valid_attestation(
        root_key, root_cert, client_data_hash
    )
    _cred_id, pubkey = verify_attestation(attestation_object, key_id, client_data_hash)

    attacker_key = ec.generate_private_key(ec.SECP256R1())
    assertion_hash = hashlib.sha256(b"session-2").digest()
    auth_data = _auth_data(_app_id_hash(), 1)
    nonce = hashlib.sha256(auth_data + assertion_hash).digest()
    bad_signature = attacker_key.sign(nonce, ec.ECDSA(hashes.SHA256()))
    assertion = cbor2.dumps({"signature": bad_signature, "authenticatorData": auth_data})

    with pytest.raises(AppAttestVerificationError, match="signature invalid"):
        verify_assertion(assertion, assertion_hash, pubkey, last_counter=0)
