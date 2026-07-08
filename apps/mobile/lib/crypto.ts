/**
 * Device identity + attested-payload crypto (docs/proof-spec.md §2–3).
 * Must stay byte-identical with backend/app/modules/attestation/crypto.py.
 */
import * as ed from '@noble/ed25519';
import { sha256, sha512 } from '@noble/hashes/sha2.js';
import { bytesToHex, hexToBytes } from '@noble/hashes/utils.js';
import { fromByteArray } from 'base64-js';
import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';

// noble-ed25519 v3 needs a sync sha512 implementation wired in.
ed.hashes.sha512 = sha512;

const KEY_PRIVKEY = 'porw.device.privkey';
const KEY_FINGERPRINT = 'porw.device.fingerprint';

export type DeviceIdentity = {
  fingerprint: string;
  pubkeyB64: string;
  privkey: Uint8Array;
};

export async function loadDeviceIdentity(): Promise<DeviceIdentity> {
  let privHex: string;
  const storedPriv = await SecureStore.getItemAsync(KEY_PRIVKEY);
  if (storedPriv) {
    privHex = storedPriv;
  } else {
    // An Ed25519 private key is 32 random bytes; hardware-backed keystores come with
    // the real attestation work — SecureStore is the dev-phase equivalent.
    privHex = bytesToHex(await Crypto.getRandomBytesAsync(32));
    await SecureStore.setItemAsync(KEY_PRIVKEY, privHex);
  }

  let fingerprint: string;
  const storedFp = await SecureStore.getItemAsync(KEY_FINGERPRINT);
  if (storedFp) {
    fingerprint = storedFp;
  } else {
    // Stand-in for a hardware-derived identifier recipe (proof-spec §2).
    fingerprint = bytesToHex(await Crypto.getRandomBytesAsync(32));
    await SecureStore.setItemAsync(KEY_FINGERPRINT, fingerprint);
  }

  const privkey = hexToBytes(privHex);
  const pubkeyB64 = fromByteArray(ed.getPublicKey(privkey));
  return { fingerprint, pubkeyB64, privkey };
}

export function sha256Hex(bytes: Uint8Array): string {
  return bytesToHex(sha256(bytes));
}

/** UTC, second precision: YYYY-MM-DDTHH:MM:SSZ (proof-spec §3). */
export function capturedAtNow(): string {
  return new Date().toISOString().replace(/\.\d+Z$/, 'Z');
}

export function computePayloadHash(
  challengeNonce: string,
  capturedAt: string,
  lat: number,
  lng: number,
  mediaSha256s: string[],
): string {
  const canonical = [
    challengeNonce,
    capturedAt,
    lat.toFixed(6),
    lng.toFixed(6),
    ...[...mediaSha256s].sort(),
  ].join('|');
  return bytesToHex(sha256(new TextEncoder().encode(canonical)));
}

export function signPayloadHash(payloadHash: string, privkey: Uint8Array): string {
  return fromByteArray(ed.sign(new TextEncoder().encode(payloadHash), privkey));
}
