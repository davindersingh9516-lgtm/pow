import { StatusBar } from 'expo-status-bar';
import { StyleSheet, Text, View } from 'react-native';

import { palette, spacing, typography } from './theme/tokens';

export default function App() {
  return (
    <View style={styles.container}>
      <Text style={styles.badge}>● VERIFIED</Text>
      <Text style={styles.title}>Proof-of-Real-World</Text>
      <Text style={styles.subtitle}>Worker app shell — Phase 0</Text>
      <StatusBar style="light" />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: palette.ink900,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
  },
  badge: {
    color: palette.verified500,
    fontSize: typography.size.sm,
    letterSpacing: 2,
  },
  title: {
    color: palette.textPrimary,
    fontSize: typography.size.xl,
    fontWeight: '600',
  },
  subtitle: {
    color: palette.textSecondary,
    fontSize: typography.size.md,
  },
});
