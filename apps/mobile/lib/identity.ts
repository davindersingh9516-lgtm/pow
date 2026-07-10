import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

import { api } from './api';
import { DeviceIdentity, loadDeviceIdentity } from './crypto';

const KEY_WORKER_ID = 'porw.worker.id';

export type AppIdentity = {
  workerId: string;
  device: DeviceIdentity;
};

/**
 * Dev bootstrap: first launch registers a worker account and generates the device
 * identity. Real signup (phone/KYC) replaces the createWorker call — the device
 * side (and its fingerprint binding at signup, threat-model D2) stays the same.
 */
export async function bootstrapIdentity(): Promise<AppIdentity> {
  const device = await loadDeviceIdentity();
  let workerId = await SecureStore.getItemAsync(KEY_WORKER_ID);
  if (!workerId) {
    const worker = await api.createWorker('mobile-worker', {
      fingerprint: device.fingerprint,
      platform: Platform.OS === 'ios' ? 'ios' : 'android',
      pubkey: device.pubkeyB64,
    });
    workerId = worker.id;
    await SecureStore.setItemAsync(KEY_WORKER_ID, workerId);
  }
  return { workerId, device };
}
