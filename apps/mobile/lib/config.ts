import { Platform } from 'react-native';

const DEFAULT_URL =
  Platform.select({
    android: 'http://10.0.2.2:8000', // Android emulator's route to the host machine
    default: 'http://127.0.0.1:8000',
  }) ?? 'http://127.0.0.1:8000';

/**
 * Backend base URL. Defaults work for emulators; a real device on the same Wi-Fi
 * needs your computer's LAN IP. Set it without a code edit via an Expo public env
 * var (same convention as the dashboard's NEXT_PUBLIC_PORW_API) — e.g. in
 * apps/mobile/.env: EXPO_PUBLIC_API_URL=http://192.168.1.20:8000
 */
export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? DEFAULT_URL;
