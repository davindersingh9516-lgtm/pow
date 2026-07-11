import * as Haptics from 'expo-haptics';
import { useEffect, useRef } from 'react';
import {
  ActivityIndicator,
  Animated,
  Pressable,
  StyleSheet,
  Text,
  View,
  ViewStyle,
} from 'react-native';

import { hitTarget, motion, palette, radius, spacing, typography } from '../theme/tokens';

export function Button({
  label,
  onPress,
  kind = 'primary',
  disabled = false,
  busy = false,
}: {
  label: string;
  onPress: () => void;
  kind?: 'primary' | 'ghost' | 'danger';
  disabled?: boolean;
  busy?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled || busy}
      onPress={() => {
        Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
        onPress();
      }}
      style={({ pressed }) => [
        styles.button,
        kind === 'primary' && { backgroundColor: palette.verified500 },
        kind === 'ghost' && styles.ghost,
        kind === 'danger' && { backgroundColor: palette.danger },
        (disabled || busy) && { opacity: 0.5 },
        pressed && { opacity: 0.8 },
      ]}
    >
      {busy ? (
        <ActivityIndicator color={kind === 'primary' ? palette.textOnAccent : palette.textPrimary} />
      ) : (
        <Text
          style={[
            styles.buttonLabel,
            { color: kind === 'primary' ? palette.textOnAccent : palette.textPrimary },
          ]}
        >
          {label}
        </Text>
      )}
    </Pressable>
  );
}

export function Pill({ label, tone = 'neutral' }: { label: string; tone?: 'neutral' | 'green' | 'amber' | 'red' | 'violet' }) {
  const colors: Record<string, { bg: string; fg: string }> = {
    neutral: { bg: palette.ink700, fg: palette.textSecondary },
    green: { bg: palette.verified900, fg: palette.verified500 },
    amber: { bg: palette.warning900, fg: palette.warning },
    red: { bg: palette.danger900, fg: palette.danger },
    violet: { bg: palette.escrow900, fg: palette.escrow },
  };
  const c = colors[tone];
  return (
    <View style={[styles.pill, { backgroundColor: c.bg }]}>
      <Text style={[styles.pillLabel, { color: c.fg }]}>{label}</Text>
    </View>
  );
}

export function Skeleton({ height = 92, style }: { height?: number; style?: ViewStyle }) {
  const pulse = useRef(new Animated.Value(0.4)).current;
  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 600, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0.4, duration: 600, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [pulse]);
  return (
    <Animated.View
      style={[{ height, borderRadius: radius.md, backgroundColor: palette.ink700, opacity: pulse }, style]}
    />
  );
}

export function EmptyState({ title, hint }: { title: string; hint: string }) {
  return (
    <View style={styles.empty}>
      <Text style={styles.emptyTitle}>{title}</Text>
      <Text style={styles.emptyHint}>{hint}</Text>
    </View>
  );
}

export function money(cents: number, currency = 'USD'): string {
  const symbol = currency === 'USD' ? '$' : `${currency} `;
  return `${symbol}${(cents / 100).toFixed(2)}`;
}

const styles = StyleSheet.create({
  button: {
    minHeight: Math.max(48, hitTarget.min),
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.xl,
  },
  ghost: {
    backgroundColor: 'transparent',
    borderWidth: 1,
    borderColor: palette.ink600,
  },
  buttonLabel: {
    fontSize: typography.size.md,
    fontFamily: typography.text.semibold,
  },
  pill: {
    borderRadius: radius.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 4,
    alignSelf: 'flex-start',
  },
  pillLabel: {
    fontSize: typography.size.xs,
    fontFamily: typography.text.semibold,
    letterSpacing: 0.5,
    textTransform: 'uppercase',
  },
  empty: {
    alignItems: 'center',
    paddingVertical: 64,
    gap: spacing.sm,
  },
  emptyTitle: {
    color: palette.textPrimary,
    fontSize: typography.size.lg,
    fontFamily: typography.text.semibold,
  },
  emptyHint: {
    color: palette.textMuted,
    fontSize: typography.size.sm,
    textAlign: 'center',
    paddingHorizontal: spacing.xl,
    fontFamily: typography.text.regular,
  },
});
