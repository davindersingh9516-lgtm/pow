/**
 * Protocol interop check: produces a payload hash + Ed25519 signature with the SAME
 * noble primitives lib/crypto.ts uses, for verification by the Python backend
 * (backend/app/modules/attestation/crypto.py). Run from apps/mobile:
 *     node scripts/interop-check.mjs > out.json
 */
import * as ed from '@noble/ed25519';
import { sha256, sha512 } from '@noble/hashes/sha2.js';
import { bytesToHex } from '@noble/hashes/utils.js';

ed.hashes.sha512 = sha512;

const priv = new Uint8Array(32).fill(7);
const pub = ed.getPublicKey(priv);

const nonce = 'a'.repeat(32);
const capturedAt = '2026-07-08T12:00:00Z';
const lat = 19.076;
const lng = 72.8777;
const mediaSha = bytesToHex(sha256(new TextEncoder().encode('demo-media-bytes')));

const canonical = [nonce, capturedAt, lat.toFixed(6), lng.toFixed(6), mediaSha].join('|');
const payloadHash = bytesToHex(sha256(new TextEncoder().encode(canonical)));
const signature = ed.sign(new TextEncoder().encode(payloadHash), priv);

console.log(
  JSON.stringify({
    pubkey_b64: Buffer.from(pub).toString('base64'),
    payload_hash: payloadHash,
    signature_b64: Buffer.from(signature).toString('base64'),
    nonce,
    captured_at: capturedAt,
    lat,
    lng,
    media_sha: mediaSha,
  }),
);
