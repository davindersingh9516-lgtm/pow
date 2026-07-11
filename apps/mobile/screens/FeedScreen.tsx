import { FlashList } from '@shopify/flash-list';
import { useCallback, useEffect, useState } from 'react';
import { Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { EmptyState, Pill, Skeleton, money } from '../components/ui';
import { Task, api } from '../lib/api';
import { palette, radius, spacing, typography } from '../theme/tokens';

const CATEGORY_LABEL: Record<string, string> = {
  retail_audit: 'Retail audit',
  address_verify: 'Address',
  asset_verify: 'Asset',
  app_testing: 'App test',
  mapping: 'Mapping',
};

export function FeedScreen({
  workerId,
  onOpenTask,
  onOpenWallet,
}: {
  workerId: string;
  onOpenTask: (task: Task) => void;
  onOpenWallet: () => void;
}) {
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [balanceCents, setBalanceCents] = useState<number | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    const [open, balance] = await Promise.all([api.openTasks(), api.balance(workerId)]);
    setTasks(open);
    setBalanceCents(balance.available_cents);
  }, [workerId]);

  useEffect(() => {
    load().catch(() => setTasks([]));
  }, [load]);

  const refresh = async () => {
    setRefreshing(true);
    try {
      await load();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.heading}>Nearby tasks</Text>
        <Pressable onPress={onOpenWallet} hitSlop={8}>
          <Pill tone="green" label={balanceCents === null ? '…' : money(balanceCents)} />
        </Pressable>
      </View>
      {tasks === null ? (
        <View style={{ gap: spacing.md }}>
          <Skeleton />
          <Skeleton />
          <Skeleton />
        </View>
      ) : (
        <FlashList
          data={tasks}
          keyExtractor={(t) => t.id}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={palette.verified500} />
          }
          contentContainerStyle={{ paddingBottom: spacing.xxl }}
          ItemSeparatorComponent={() => <View style={{ height: spacing.md }} />}
          ListEmptyComponent={
            <EmptyState
              title="No open tasks right now"
              hint="Seed some with: python -m app.scripts.seed_demo — then pull to refresh."
            />
          }
          renderItem={({ item }) => (
            <Pressable onPress={() => onOpenTask(item)} style={({ pressed }) => [styles.card, pressed && { opacity: 0.85 }]}>
              <Text style={styles.cardTitle} numberOfLines={2}>
                {item.title}
              </Text>
              <View style={styles.cardRow}>
                <Pill label={CATEGORY_LABEL[item.category] ?? item.category} />
                <Text style={styles.price}>{money(item.price_cents, item.currency)}</Text>
              </View>
            </Pressable>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, paddingHorizontal: spacing.lg, gap: spacing.lg },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingTop: spacing.sm,
  },
  heading: {
    color: palette.textPrimary,
    fontSize: typography.size.xl,
    fontFamily: typography.text.semibold,
  },
  card: {
    backgroundColor: palette.ink800,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: palette.ink600,
    padding: spacing.lg,
    gap: spacing.md,
  },
  cardTitle: {
    color: palette.textPrimary,
    fontSize: typography.size.md,
    fontFamily: typography.text.semibold,
  },
  cardRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  price: {
    color: palette.verified500,
    fontSize: typography.size.lg,
    fontFamily: typography.display.bold,
  },
});
