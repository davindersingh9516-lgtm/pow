import { API_URL } from './config';

export type Task = {
  id: string;
  poster_id: string;
  category: string;
  title: string;
  status: string;
  escrow_status: string;
  tier: string;
  price_cents: number;
  currency: string;
  lat: number;
  lng: number;
  radius_m: number;
  claimed_by: string | null;
  claim_expires_at: string | null;
};

export type Proof = {
  id: string;
  task_id: string;
  status: string;
  ai_checks: Record<string, unknown>;
};

export type CaptureSession = {
  id: string;
  challenge_nonce: string;
  expires_at: string;
};

export type Balance = {
  available_cents: number;
  escrow_cents: number;
  withdrawable_cents: number;
  currency: string;
};

export type Transaction = {
  id: string;
  kind: string;
  account_kind: string;
  amount_cents: number;
  currency: string;
  created_at: string;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    detail: string,
  ) {
    super(detail);
  }
}

async function request<T>(
  path: string,
  opts: { method?: string; userId?: string; body?: unknown } = {},
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: opts.method ?? 'GET',
      headers: {
        'Content-Type': 'application/json',
        ...(opts.userId ? { 'X-User-Id': opts.userId } : {}),
      },
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
  } catch {
    throw new ApiError(0, `Backend unreachable at ${API_URL} — is uvicorn running?`);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = (body as { detail?: string }).detail ?? `HTTP ${res.status}`;
    throw new ApiError(res.status, detail);
  }
  return body as T;
}

export const api = {
  createWorker: (
    displayName: string,
    device: { fingerprint: string; platform: string; pubkey: string },
  ) =>
    request<{ id: string }>('/v1/users', {
      method: 'POST',
      body: { role: 'worker', display_name: displayName, device },
    }),
  openTasks: () => request<Task[]>('/v1/tasks?status=open'),
  task: (id: string) => request<Task>(`/v1/tasks/${id}`),
  claim: (id: string, userId: string) =>
    request<Task>(`/v1/tasks/${id}/claim`, { method: 'POST', userId }),
  balance: (userId: string) => request<Balance>('/v1/wallet/balance', { userId }),
  transactions: (userId: string) =>
    request<Transaction[]>('/v1/wallet/transactions', { userId }),
  openCaptureSession: (
    taskId: string,
    userId: string,
    device: { device_fingerprint: string; device_platform: string; device_pubkey: string },
  ) =>
    request<CaptureSession>(`/v1/tasks/${taskId}/capture-session`, {
      method: 'POST',
      userId,
      body: device,
    }),
  submitProof: (taskId: string, userId: string, body: unknown) =>
    request<Proof>(`/v1/tasks/${taskId}/proof`, { method: 'POST', userId, body }),
  uploadMedia: (userId: string, kind: 'photo' | 'video', dataB64: string) =>
    request<{ storage_key: string; sha256: string }>('/v1/media/upload', {
      method: 'POST',
      userId,
      body: { kind, data_b64: dataB64 },
    }),
  registerPushToken: (userId: string, token: string, platform: string) =>
    request<void>('/v1/notifications/token', {
      method: 'PUT',
      userId,
      body: { token, platform },
    }),
};
