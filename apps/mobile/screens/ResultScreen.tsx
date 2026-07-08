import { StyleSheet, Text, View } from 'react-native';

import { Button, Pill } from '../components/ui';
import { Proof } from '../lib/api';
import { palette, radius, spacing, typography } from '../theme/tokens';

const CHECK_LABEL: Record<string, string> = {
  gps_within_radius: 'GPS inside task geofence',
  duplicate_media: 'Media never seen before',
  attestation_valid: 'Device integrity attested',
};

export function ResultScreen({ proof, onBack }: { proof: Proof; onBack: () => void }) {
  const accepted = proof.status === 'accepted';
  const checks = proof.ai_checks ?? {};

  return (
    <View style={styles.container}>
      <View style={[styles.hero, accepted ? styles.heroAccepted : styles.heroReview]}>
        <Text style={styles.heroIcon}>{accepted ? '✓' : '⏳'}</Text>
        <Text style={styles.heroTitle}>
          {accepted ? 'Proof verified — payment released' : 'Proof under review'}
        </Text>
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
    fontWeight: '700',
    textAlign: 'center',
  },
  heroHint: { color: palette.textSecondary, fontSize: typography.size.sm, textAlign: 'center' },
  checks: {
    backgroundColor: palette.ink800,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.lg,
    gap: spacing.md,
  },
  checksTitle: { color: palette.textMuted, fontSize: typography.size.xs, letterSpacing: 1 },
  checkRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  checkLabel: { color: palette.textPrimary, fontSize: typography.size.sm },
});
