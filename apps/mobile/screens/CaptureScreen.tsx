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

import { Button } from '../components/ui';
import { ApiError, CaptureSession, Proof, Task, api } from '../lib/api';
import {
  capturedAtNow,
  computePayloadHash,
  sha256Hex,
  signPayloadHash,
} from '../lib/crypto';
import { AppIdentity } from '../lib/identity';
import { overlay, palette, radius, spacing, typography } from '../theme/tokens';

type Phase =
  | { name: 'permission' }
  | { name: 'opening-session' }
  | { name: 'ready'; session: CaptureSession }
  | { name: 'submitting'; step: string }
  | { name: 'error'; message: string };

// Mirrors the exact step strings set below — drives the progress dots.
const STEPS = ['Capturing', 'Locking GPS', 'Uploading photo', 'Signing payload', 'Submitting proof'];

function StepProgress({ current }: { current: string }) {
  const idx = STEPS.findIndex((s) => current.startsWith(s));
  return (
    <View style={styles.stepRow}>
      {STEPS.map((s, i) => (
        <View
          key={s}
          style={[
            styles.stepDot,
            i < idx && styles.stepDotDone,
            i === idx && styles.stepDotActive,
          ]}
        />
      ))}
    </View>
  );
}

function ViewfinderFrame() {
  return (
    <View style={styles.frameWrap} pointerEvents="none">
      <View style={styles.frame}>
        <View style={[styles.corner, styles.cornerTL]} />
        <View style={[styles.corner, styles.cornerTR]} />
        <View style={[styles.corner, styles.cornerBL]} />
        <View style={[styles.corner, styles.cornerBR]} />
      </View>
    </View>
  );
}

export function CaptureScreen({
  task,
  identity,
  onDone,
}: {
  task: Task;
  identity: AppIdentity;
  onDone: (proof: Proof, task: Task) => void;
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
      onDone(proof, task);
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
      {phase.name === 'ready' && <ViewfinderFrame />}
      <View style={styles.overlayTop}>
        <Text style={styles.instruction} numberOfLines={2}>
          {task.title}
        </Text>
        {phase.name === 'ready' && (
          <View style={styles.challengeCard}>
            <Text style={styles.challengeLabel}>Show this code if asked</Text>
            <Text style={styles.challengeCode}>
              {phase.session.challenge_nonce.slice(0, 8).toUpperCase()}
            </Text>
          </View>
        )}
      </View>
      <View style={styles.overlayBottom}>
        {phase.name === 'ready' ? (
          <>
            <Text style={styles.hint}>Frame the subject inside the guide, then capture.</Text>
            <Button label="◉  Capture proof" onPress={() => capture(phase.session)} />
          </>
        ) : phase.name === 'submitting' ? (
          <>
            <StepProgress current={phase.step} />
            <Text style={styles.step}>{phase.step}</Text>
          </>
        ) : (
          <Text style={styles.step}>Opening attested session…</Text>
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
  frameWrap: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  frame: { width: '78%', aspectRatio: 1.1 },
  corner: { position: 'absolute', width: 28, height: 28, borderColor: palette.verified500 },
  cornerTL: { top: 0, left: 0, borderTopWidth: 3, borderLeftWidth: 3, borderTopLeftRadius: radius.sm },
  cornerTR: {
    top: 0,
    right: 0,
    borderTopWidth: 3,
    borderRightWidth: 3,
    borderTopRightRadius: radius.sm,
  },
  cornerBL: {
    bottom: 0,
    left: 0,
    borderBottomWidth: 3,
    borderLeftWidth: 3,
    borderBottomLeftRadius: radius.sm,
  },
  cornerBR: {
    bottom: 0,
    right: 0,
    borderBottomWidth: 3,
    borderRightWidth: 3,
    borderBottomRightRadius: radius.sm,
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
    backgroundColor: overlay.scrim,
    borderRadius: radius.lg,
    padding: spacing.lg,
  },
  challengeCard: {
    alignSelf: 'flex-start',
    backgroundColor: overlay.scrim,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: palette.verified900,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    gap: 2,
  },
  challengeLabel: {
    color: palette.textSecondary,
    fontSize: typography.size.xs,
    fontFamily: typography.text.medium,
    letterSpacing: 0.5,
  },
  challengeCode: {
    color: palette.verified500,
    fontSize: typography.size.lg,
    fontFamily: typography.display.semibold,
    letterSpacing: 2,
  },
  title: {
    color: palette.textPrimary,
    fontSize: typography.size.lg,
    fontFamily: typography.text.semibold,
  },
  instruction: {
    color: palette.textPrimary,
    fontSize: typography.size.md,
    fontFamily: typography.text.semibold,
    textShadowColor: overlay.textShadow,
    textShadowRadius: 4,
  },
  hint: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
  step: {
    color: palette.verified500,
    fontSize: typography.size.md,
    textAlign: 'center',
    fontFamily: typography.text.medium,
  },
  error: {
    color: palette.danger,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
  stepRow: { flexDirection: 'row', gap: spacing.xs, justifyContent: 'center' },
  stepDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: palette.ink600 },
  stepDotActive: { backgroundColor: palette.verified500, width: 20 },
  stepDotDone: { backgroundColor: palette.verified600 },
});
