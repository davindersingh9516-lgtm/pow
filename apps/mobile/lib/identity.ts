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
 * identity. Real signup (phone/KYC + hardware attestation at enrolment) replaces
 * the createWorker call — the device side stays the same.
 */
export async function bootstrapIdentity(): Promise<AppIdentity> {
  const device = await loadDeviceIdentity();
  let workerId = await SecureStore.getItemAsync(KEY_WORKER_ID);
  if (!workerId) {
    const worker = await api.createWorker('mobile-worker');
    workerId = worker.id;
    await SecureStore.setItemAsync(KEY_WORKER_ID, workerId);
  }
  return { workerId, device };
}
