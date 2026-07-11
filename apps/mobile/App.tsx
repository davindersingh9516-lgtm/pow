import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { Pressable, SafeAreaView, StyleSheet, Text, View } from 'react-native';

import { Button } from './components/ui';
import { Proof, Task } from './lib/api';
import { AppIdentity, bootstrapIdentity } from './lib/identity';
import { registerForPushNotifications } from './lib/pushNotifications';
import { CaptureScreen } from './screens/CaptureScreen';
import { FeedScreen } from './screens/FeedScreen';
import { ResultScreen } from './screens/ResultScreen';
import { TaskScreen } from './screens/TaskScreen';
import { WalletScreen } from './screens/WalletScreen';
import { palette, spacing, typography } from './theme/tokens';
import { useAppFonts } from './theme/useAppFonts';

// Minimal in-memory stack; a real navigator lands with the design pass.
type Screen =
  | { name: 'feed' }
  | { name: 'task'; task: Task }
  | { name: 'capture'; task: Task }
  | { name: 'result'; proof: Proof; task: Task }
  | { name: 'wallet' };

export default function App() {
  const fontsLoaded = useAppFonts();
  const [identity, setIdentity] = useState<AppIdentity | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [screen, setScreen] = useState<Screen>({ name: 'feed' });

  const boot = () => {
    setBootError(null);
    bootstrapIdentity()
      .then((id) => {
        setIdentity(id);
        registerForPushNotifications(id.workerId); // best-effort, never blocks boot
      })
      .catch((e) => setBootError(String(e?.message ?? e)));
  };
  useEffect(boot, []);

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="light" />
      <View style={styles.topBar}>
        {screen.name !== 'feed' ? (
          <Pressable onPress={() => setScreen({ name: 'feed' })} hitSlop={12}>
            <Text style={styles.back}>←  Tasks</Text>
          </Pressable>
        ) : (
          <Text style={styles.brand}>
            <Text style={{ color: palette.verified500 }}>●</Text> Proof-of-Real-World
          </Text>
        )}
      </View>

      {!fontsLoaded || !identity ? (
        <View style={styles.center}>
          {bootError ? (
            <>
              <Text style={styles.errorTitle}>Can't reach the backend</Text>
              <Text style={styles.errorHint}>{bootError}</Text>
              <Button label="Retry" onPress={boot} />
            </>
          ) : (
            <Text style={styles.errorHint}>Setting up your verified identity…</Text>
          )}
        </View>
      ) : screen.name === 'feed' ? (
        <FeedScreen
          workerId={identity.workerId}
          onOpenTask={(task) => setScreen({ name: 'task', task })}
          onOpenWallet={() => setScreen({ name: 'wallet' })}
        />
      ) : screen.name === 'task' ? (
        <TaskScreen
          task={screen.task}
          workerId={identity.workerId}
          onStartCapture={(task) => setScreen({ name: 'capture', task })}
        />
      ) : screen.name === 'capture' ? (
        <CaptureScreen
          task={screen.task}
          identity={identity}
          onDone={(proof, task) => setScreen({ name: 'result', proof, task })}
        />
      ) : screen.name === 'result' ? (
        <ResultScreen
          proof={screen.proof}
          identity={identity}
          onBack={() => setScreen({ name: 'feed' })}
        />
      ) : (
        <WalletScreen workerId={identity.workerId} />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: palette.ink900 },
  topBar: { paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  brand: {
    color: palette.textPrimary,
    fontSize: typography.size.md,
    fontFamily: typography.text.semibold,
  },
  back: {
    color: palette.textSecondary,
    fontSize: typography.size.md,
    fontFamily: typography.text.medium,
  },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.lg,
    paddingHorizontal: spacing.xl,
  },
  errorTitle: {
    color: palette.textPrimary,
    fontSize: typography.size.lg,
    fontFamily: typography.text.semibold,
  },
  errorHint: {
    color: palette.textSecondary,
    fontSize: typography.size.sm,
    textAlign: 'center',
    fontFamily: typography.text.regular,
  },
});
