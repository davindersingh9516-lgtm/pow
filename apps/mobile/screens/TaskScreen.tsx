import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Button, Pill, money } from '../components/ui';
import { ApiError, Task, api } from '../lib/api';
import { palette, radius, spacing, typography } from '../theme/tokens';

const TIER_LABEL: Record<string, string> = {
  ai_only: 'AI verified',
  single_validator: 'Human verified',
  consensus_2of3: 'Consensus 2-of-3',
};

export function TaskScreen({
  task: initial,
  workerId,
  onStartCapture,
}: {
  task: Task;
  workerId: string;
  onStartCapture: (task: Task) => void;
}) {
  const [task, setTask] = useState(initial);
  const [claiming, setClaiming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const claimedByMe = task.status === 'claimed' && task.claimed_by === workerId;

  const claim = async () => {
    setClaiming(true);
    setError(null);
    try {
      setTask(await api.claim(task.id, workerId));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Claim failed');
    } finally {
      setClaiming(false);
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.title}>{task.title}</Text>
      <View style={styles.rowWrap}>
        <Pill tone="violet" label={task.escrow_status === 'held' ? '✓ Funds escrowed' : task.escrow_status} />
        <Pill label={TIER_LABEL[task.tier] ?? task.tier} />
      </View>

      <View style={styles.priceCard}>
        <Text style={styles.priceLabel}>You earn on approval</Text>
        <Text style={styles.price}>{money(task.price_cents, task.currency)}</Text>
        <Text style={styles.priceHint}>
          Escrowed up front — released the moment your attested proof is accepted.
        </Text>
      </View>

      {error && <Text style={styles.error}>{error}</Text>}

      {claimedByMe ? (
        <Button label="Start attested capture" onPress={() => onStartCapture(task)} />
      ) : (
        <Button
          label={task.status === 'open' ? 'Claim this task' : `Not claimable (${task.status})`}
          onPress={claim}
          disabled={task.status !== 'open'}
          busy={claiming}
        />
      )}
      {claimedByMe && (
        <Text style={styles.claimHint}>
          Claim expires {task.claim_expires_at ? new Date(task.claim_expires_at).toLocaleTimeString() : 'soon'} —
          submit before then.
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, paddingHorizontal: spacing.lg, gap: spacing.lg, paddingTop: spacing.sm },
  title: {
    color: palette.textPrimary,
    fontSize: typography.size.xl,
    fontFamily: typography.text.semibold,
  },
  rowWrap: { flexDirection: 'row', gap: spacing.sm },
  priceCard: {
    backgroundColor: palette.ink800,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.xl,
    alignItems: 'center',
    gap: spacing.sm,
  },
  priceLabel: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    fontFamily: typography.text.regular,
  },
  price: {
    color: palette.verified500,
    fontSize: typography.size.hero,
    fontFamily: typography.display.bold,
  },
  priceHint: {
    color: palette.textMuted,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
  error: { color: palette.danger, fontSize: typography.size.sm, fontFamily: typography.text.regular },
  claimHint: {
    color: palette.textMuted,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
});
