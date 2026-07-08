import { Platform } from 'react-native';

/**
 * Backend base URL.
 * - Android emulator reaches the host machine at 10.0.2.2.
 * - A real device (Expo Go) needs your computer's LAN IP, e.g. http://192.168.1.20:8000 —
 *   set it here while testing on hardware.
 */
export const API_URL =
  Platform.select({
    android: 'http://10.0.2.2:8000',
    default: 'http://127.0.0.1:8000',
  }) ?? 'http://127.0.0.1:8000';
