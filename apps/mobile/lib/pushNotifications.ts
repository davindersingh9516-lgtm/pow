import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

import { api } from './api';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
    shouldShowBanner: true,
    shouldShowList: true,
  }),
});

/**
 * Requests permission, obtains an Expo push token, and registers it with the
 * backend (PUT /v1/notifications/token) so payment/dispute/retake pushes have
 * somewhere to go. Best-effort by design — a denied permission or missing
 * physical-device push service must never block the worker from using the app.
 */
export async function registerForPushNotifications(workerId: string): Promise<void> {
  if (!Device.isDevice) {
    return; // push tokens aren't available on simulators/emulators
  }
  try {
    const existing = await Notifications.getPermissionsAsync();
    let status = existing.status;
    if (status !== 'granted') {
      status = (await Notifications.requestPermissionsAsync()).status;
    }
    if (status !== 'granted') {
      return;
    }
    const projectId = Constants.expoConfig?.extra?.eas?.projectId;
    const token = (await Notifications.getExpoPushTokenAsync(projectId ? { projectId } : undefined))
      .data;
    await api.registerPushToken(workerId, token, Platform.OS === 'ios' ? 'ios' : 'android');
  } catch {
    // Non-fatal: push is a nice-to-have, not on the critical path to earning.
  }
}
