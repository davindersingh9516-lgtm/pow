import { useCallback, useEffect, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { Skeleton, money } from '../components/ui';
import { Balance, Transaction, api } from '../lib/api';
import { useCountUp } from '../lib/useCountUp';
import { palette, radius, spacing, typography } from '../theme/tokens';

const KIND_LABEL: Record<string, string> = {
  escrow_release: 'Task payment received',
  deposit: 'Deposit',
  withdrawal: 'Withdrawal',
  dispute_refund: 'Payment reversed (dispute)',
  dispute_fee_refund: 'Dispute fee refunded',
  dispute_fee: 'Dispute fee charged',
};

export function WalletScreen({ workerId }: { workerId: string }) {
  const [balance, setBalance] = useState<Balance | null>(null);
  const [txns, setTxns] = useState<Transaction[] | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    const [b, t] = await Promise.all([api.balance(workerId), api.transactions(workerId)]);
    setBalance(b);
    setTxns(t.filter((row) => row.account_kind === 'available'));
  }, [workerId]);

  useEffect(() => {
    load().catch(() => setTxns([]));
    const id = setInterval(() => load().catch(() => {}), 5000);
    return () => clearInterval(id);
  }, [load]);

  const refresh = async () => {
    setRefreshing(true);
    try {
      await load();
    } finally {
      setRefreshing(false);
    }
  };

  const animatedCents = useCountUp(balance?.available_cents ?? 0);

  return (
    <View style={styles.container}>
      <View style={styles.hero}>
        <Text style={styles.heroLabel}>Available balance</Text>
        {balance === null ? (
          <Skeleton height={44} style={styles.heroSkeleton} />
        ) : (
          <Text style={styles.heroValue}>{money(animatedCents)}</Text>
        )}
        {balance !== null && balance.escrow_cents > 0 && (
          <Text style={styles.heroSub}>{money(balance.escrow_cents)} pending in escrow</Text>
        )}
      </View>

      <Text style={styles.sectionTitle}>RECENT ACTIVITY</Text>
      {txns === null ? (
        <View style={{ gap: spacing.sm }}>
          <Skeleton height={52} />
          <Skeleton height={52} />
        </View>
      ) : (
        <FlatList
          data={txns}
          keyExtractor={(t) => t.id}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={palette.verified500} />
          }
          contentContainerStyle={{ gap: spacing.sm, paddingBottom: spacing.xxl }}
          ListEmptyComponent={
            <Text style={styles.emptyHint}>
              No activity yet — complete a task to see your first payment here.
            </Text>
          }
          renderItem={({ item }) => (
            <View style={styles.row}>
              <View style={styles.rowText}>
                <Text style={styles.rowLabel}>{KIND_LABEL[item.kind] ?? item.kind}</Text>
                <Text style={styles.rowTime}>{new Date(item.created_at).toLocaleString()}</Text>
              </View>
              <Text style={[styles.rowAmount, item.amount_cents < 0 && styles.rowAmountNegative]}>
                {item.amount_cents >= 0 ? '+' : '−'}
                {money(Math.abs(item.amount_cents))}
              </Text>
            </View>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, paddingHorizontal: spacing.lg, gap: spacing.lg, paddingTop: spacing.sm },
  hero: {
    backgroundColor: palette.ink800,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.xl,
    alignItems: 'center',
    gap: spacing.xs,
  },
  heroSkeleton: { width: 160, marginVertical: spacing.xs },
  heroLabel: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    fontFamily: typography.text.medium,
  },
  heroValue: {
    color: palette.verified500,
    fontSize: typography.size.hero,
    fontFamily: typography.display.bold,
  },
  heroSub: {
    color: palette.textMuted,
    fontSize: typography.size.sm,
    fontFamily: typography.text.regular,
  },
  sectionTitle: {
    color: palette.textMuted,
    fontSize: typography.size.xs,
    letterSpacing: 1,
    fontFamily: typography.text.semibold,
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: palette.ink800,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.md,
    gap: spacing.md,
  },
  rowText: { flex: 1, gap: 2 },
  rowLabel: {
    color: palette.textPrimary,
    fontSize: typography.size.sm,
    fontFamily: typography.text.regular,
  },
  rowTime: {
    color: palette.textMuted,
    fontSize: typography.size.xs,
    fontFamily: typography.text.regular,
  },
  rowAmount: {
    color: palette.verified500,
    fontSize: typography.size.sm,
    fontFamily: typography.display.semibold,
  },
  rowAmountNegative: { color: palette.textSecondary },
  emptyHint: {
    color: palette.textMuted,
    fontSize: typography.size.sm,
    textAlign: 'center',
    paddingVertical: spacing.xl,
    fontFamily: typography.text.regular,
  },
});
