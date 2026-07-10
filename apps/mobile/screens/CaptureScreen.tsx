/**
 * Guided attested-capture flow (proof-spec.md): open a capture session, shoot inside
 * it, sign the canonical payload on-device, submit. This screen IS the product
 * (blueprint §7.4) — every state is designed, nothing is a blank spinner.
 */
import { toByteArray } from 'base64-js';
import { CameraView, useCameraPermissions } from 'expo-camera';
import * as Haptics from 'expo-haptics';
import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';

import { Button, Pill } from '../components/ui';
import { ApiError, CaptureSession, Proof, Task, api } from '../lib/api';
import {
  capturedAtNow,
  computePayloadHash,
  sha256Hex,
  signPayloadHash,
} from '../lib/crypto';
import { AppIdentity } from '../lib/identity';
import { palette, radius, spacing, typography } from '../theme/tokens';

type Phase =
  | { name: 'permission' }
  | { name: 'opening-session' }
  | { name: 'ready'; session: CaptureSession }
  | { name: 'submitting'; step: string }
  | { name: 'error'; message: string };

export function CaptureScreen({
  task,
  identity,
  onDone,
}: {
  task: Task;
  identity: AppIdentity;
  onDone: (proof: Proof) => void;
}) {
  const [permission, requestPermission] = useCameraPermissions();
  const [phase, setPhase] = useState<Phase>({ name: 'permission' });
  const cameraRef = useRef<CameraView>(null);

  const openSession = async () => {
    setPhase({ name: 'opening-session' });
    try {
      const session = await api.openCaptureSession(task.id, identity.workerId, {
        device_fingerprint: identity.device.fingerprint,
        device_platform: Platform.OS === 'ios' ? 'ios' : 'android',
        device_pubkey: identity.device.pubkeyB64,
      });
      setPhase({ name: 'ready', session });
    } catch (e) {
      setPhase({ name: 'error', message: e instanceof ApiError ? e.message : String(e) });
    }
  };

  useEffect(() => {
    if (permission?.granted) {
      openSession();
    } else if (permission && !permission.granted) {
      requestPermission();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [permission?.granted]);

  const capture = async (session: CaptureSession) => {
    try {
      setPhase({ name: 'submitting', step: 'Capturing…' });
      const photo = await cameraRef.current?.takePictureAsync({ quality: 0.7, base64: true });
      if (!photo?.base64) throw new Error('capture failed');
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);

      setPhase({ name: 'submitting', step: 'Locking GPS…' });
      const position = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });
      const lat = Number(position.coords.latitude.toFixed(6));
      const lng = Number(position.coords.longitude.toFixed(6));

      setPhase({ name: 'submitting', step: 'Uploading photo…' });
      const mediaSha = sha256Hex(toByteArray(photo.base64));
      const uploaded = await api.uploadMedia(identity.workerId, 'photo', photo.base64);
      if (uploaded.sha256 !== mediaSha) {
        // Server-computed hash must match ours, or the upload was corrupted/tampered in transit.
        throw new Error('upload integrity check failed — please retake');
      }

      setPhase({ name: 'submitting', step: 'Signing payload…' });
      const capturedAt = capturedAtNow();
      const payloadHash = computePayloadHash(session.challenge_nonce, capturedAt, lat, lng, [mediaSha]);
      const signature = signPayloadHash(payloadHash, identity.device.privkey);

      setPhase({ name: 'submitting', step: 'Submitting proof…' });
      const proof = await api.submitProof(task.id, identity.workerId, {
        capture_session_id: session.id,
        // Dev-stub token; the Play Integrity / App Attest call slots in here.
        attestation_token: JSON.stringify({
          provider: 'dev-stub',
          nonce: session.challenge_nonce,
          integrity: 'pass',
        }),
        lat,
        lng,
        captured_at: capturedAt,
        payload_hash: payloadHash,
        payload_signature: signature,
        media: [
          {
            kind: 'photo',
            storage_key: uploaded.storage_key,
            sha256: mediaSha,
            phash: mediaSha.slice(0, 16), // TODO: real perceptual hash
          },
        ],
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      onDone(proof);
    } catch (e) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      setPhase({ name: 'error', message: e instanceof ApiError ? e.message : String(e) });
    }
  };

  if (!permission?.granted) {
    return (
      <View style={styles.center}>
        <Text style={styles.title}>Camera access needed</Text>
        <Text style={styles.hint}>
          Proofs are captured in-app only — gallery uploads are never accepted.
        </Text>
        <Button label="Grant camera access" onPress={requestPermission} />
      </View>
    );
  }

  if (phase.name === 'error') {
    return (
      <View style={styles.center}>
        <Text style={styles.title}>Capture failed</Text>
        <Text style={styles.error}>{phase.message}</Text>
        <Button label="Try again (new session)" onPress={openSession} />
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <CameraView ref={cameraRef} style={styles.camera} facing="back" />
      <View style={styles.overlayTop}>
        <Text style={styles.instruction} numberOfLines={2}>
          {task.title}
        </Text>
        {phase.name === 'ready' && (
          <Pill tone="green" label={`CODE ${phase.session.challenge_nonce.slice(0, 8).toUpperCase()}`} />
        )}
      </View>
      <View style={styles.overlayBottom}>
        {phase.name === 'ready' ? (
          <>
            <Text style={styles.hint}>Frame the subject, then capture. GPS + time are sealed in.</Text>
            <Button label="◉  Capture proof" onPress={() => capture(phase.session)} />
          </>
        ) : (
          <Text style={styles.step}>
            {phase.name === 'submitting' ? phase.step : 'Opening attested session…'}
          </Text>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  camera: { flex: 1 },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.lg,
    paddingHorizontal: spacing.xl,
  },
  overlayTop: {
    position: 'absolute',
    top: spacing.lg,
    left: spacing.lg,
    right: spacing.lg,
    gap: spacing.sm,
  },
  overlayBottom: {
    position: 'absolute',
    bottom: spacing.xxl,
    left: spacing.lg,
    right: spacing.lg,
    gap: spacing.md,
    backgroundColor: 'rgba(10, 11, 13, 0.75)',
    borderRadius: radius.lg,
    padding: spacing.lg,
  },
  title: { color: palette.textPrimary, fontSize: typography.size.lg, fontWeight: '700' },
  instruction: {
    color: palette.textPrimary,
    fontSize: typography.size.md,
    fontWeight: '600',
    textShadowColor: 'rgba(0,0,0,0.8)',
    textShadowRadius: 4,
  },
  hint: { color: palette.textSecondary, fontSize: typography.size.sm, textAlign: 'center' },
  step: { color: palette.verified500, fontSize: typography.size.md, textAlign: 'center' },
  error: { color: palette.danger, fontSize: typography.size.sm, textAlign: 'center' },
});
