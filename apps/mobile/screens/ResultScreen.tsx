import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withSequence,
  withSpring,
  withTiming,
} from 'react-native-reanimated';

import { Button, Pill, money } from '../components/ui';
import { Proof, api } from '../lib/api';
import { AppIdentity } from '../lib/identity';
import { useCountUp } from '../lib/useCountUp';
import { palette, radius, spacing, typography } from '../theme/tokens';

const CHECK_LABEL: Record<string, string> = {
  gps_within_radius: 'GPS inside task geofence',
  duplicate_media: 'Media never seen before',
  attestation_valid: 'Device integrity attested',
};

export function ResultScreen({
  proof,
  identity,
  onBack,
}: {
  proof: Proof;
  identity: AppIdentity;
  onBack: () => void;
}) {
  const accepted = proof.status === 'accepted';
  const checks = proof.ai_checks ?? {};

  // Celebration moment (blueprint §7.3): the hero icon pops in, and — on the
  // instant-pay path — the new wallet balance counts up from zero.
  const scale = useSharedValue(0.5);
  const opacity = useSharedValue(0);
  const [balanceCents, setBalanceCents] = useState<number | null>(null);
  const animatedBalance = useCountUp(accepted ? (balanceCents ?? 0) : 0, 900);

  useEffect(() => {
    scale.value = withSequence(withSpring(1.15, { damping: 6 }), withSpring(1, { damping: 8 }));
    opacity.value = withTiming(1, { duration: 250 });
  }, [opacity, scale]);

  useEffect(() => {
    if (!accepted) return;
    api
      .balance(identity.workerId)
      .then((b) => setBalanceCents(b.available_cents))
      .catch(() => {});
  }, [accepted, identity.workerId]);

  const iconStyle = useAnimatedStyle(() => ({
    transform: [{ scale: scale.value }],
    opacity: opacity.value,
  }));

  return (
    <View style={styles.container}>
      <View style={[styles.hero, accepted ? styles.heroAccepted : styles.heroReview]}>
        <Animated.Text style={[styles.heroIcon, iconStyle]}>
          {accepted ? '✓' : '⏳'}
        </Animated.Text>
        <Text style={styles.heroTitle}>
          {accepted ? 'Proof verified — payment released' : 'Proof under review'}
        </Text>
        {accepted && balanceCents !== null && (
          <>
            <Text style={styles.heroAmountLabel}>New wallet balance</Text>
            <Text style={styles.heroAmount}>{money(animatedBalance)}</Text>
          </>
        )}
        <Text style={styles.heroHint}>
          {accepted
            ? 'The escrow just moved to your wallet. Nice work.'
            : 'A validator will review it shortly. You will see the payout in your wallet on approval.'}
        </Text>
      </View>

      <View style={styles.checks}>
        <Text style={styles.checksTitle}>Verification trail</Text>
        {Object.entries(CHECK_LABEL).map(([key, label]) => {
          const raw = checks[key];
          const pass = key === 'duplicate_media' ? raw === false : raw === true;
          return (
            <View key={key} style={styles.checkRow}>
              <Text style={styles.checkLabel}>{label}</Text>
              <Pill tone={pass ? 'green' : 'amber'} label={pass ? 'PASS' : 'FLAG'} />
            </View>
          );
        })}
      </View>

      <Button label="Back to tasks" onPress={onBack} kind="ghost" />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, paddingHorizontal: spacing.lg, gap: spacing.xl, paddingTop: spacing.sm },
  hero: {
    borderRadius: radius.lg,
    padding: spacing.xxl,
    alignItems: 'center',
    gap: spacing.md,
    borderWidth: 1,
  },
  heroAccepted: { backgroundColor: palette.verified900, borderColor: palette.verified600 },
  heroReview: { backgroundColor: palette.ink800, borderColor: palette.ink600 },
  heroIcon: { fontSize: 48, color: palette.verified500 },
  heroTitle: {
    color: palette.textPrimary,
    fontSize: typography.size.lg,
    fontFamily: typography.text.semibold,
    textAlign: 'center',
  },
  heroAmountLabel: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    fontFamily: typography.text.medium,
    marginTop: spacing.xs,
  },
  heroAmount: {
    color: palette.verified500,
    fontSize: typography.size.hero,
    fontFamily: typography.display.bold,
  },
  heroHint: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
  checks: {
    backgroundColor: palette.ink800,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.lg,
    gap: spacing.md,
  },
  checksTitle: {
    color: palette.textMuted,
    fontSize: typography.size.xs,
    letterSpacing: 1,
    fontFamily: typography.text.semibold,
  },
  checkRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  checkLabel: {
    color: palette.textPrimary,
    fontSize: typography.size.sm,
    fontFamily: typography.text.regular,
  },
});
