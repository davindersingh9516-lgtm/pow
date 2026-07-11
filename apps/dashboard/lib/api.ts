export const API_URL = process.env.NEXT_PUBLIC_PORW_API ?? "http://127.0.0.1:8000";

export type ProofRow = {
  id: string;
  task_id: string;
  task_title?: string;
  worker_id: string;
  status: string;
  lat: number;
  lng: number;
  captured_at: string;
  created_at: string;
  ai_checks: Record<string, unknown>;
  media: { id: string; kind: string; storage_key: string; sha256: string }[];
};

export type Stats = {
  open_tasks: number;
  paid_tasks: number;
  proofs_total: number;
  proofs_in_validation: number;
  proofs_accepted: number;
  proofs_rejected: number;
  proofs_flagged: number;
  escrow_held_cents: number;
};

export type Dispute = {
  id: string;
  task_id: string;
  proof_id: string;
  status: string;
  reason: string;
  fee_cents: number;
  resolution_note: string | null;
  created_at: string;
  resolved_at: string | null;
};

export type KybRecord = {
  user_id: string;
  org_name: string;
  status: string;
  review_note: string | null;
  submitted_at: string;
};

export type KycRecord = {
  user_id: string;
  full_name: string;
  id_document_type: string;
  id_document_reference: string;
  status: string;
  review_note: string | null;
  submitted_at: string;
};

export type SafetyReport = {
  id: string;
  task_id: string;
  category: string;
  details: string;
  status: string;
  created_at: string;
};

// Dev identity: the dashboard runs as an auto-provisioned admin user (X-User-Id
// header auth is a dev placeholder across the stack — see backend app/core/auth.py).
let adminPromise: Promise<string> | null = null;

function ensureAdmin(): Promise<string> {
  adminPromise ??= (async () => {
    const stored = localStorage.getItem("porw.admin.id");
    if (stored) return stored;
    const res = await fetch(`${API_URL}/v1/users`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: "admin", display_name: "ops-dashboard" }),
    });
    if (!res.ok) throw new Error(`backend unreachable at ${API_URL}`);
    const user = (await res.json()) as { id: string };
    localStorage.setItem("porw.admin.id", user.id);
    return user.id;
  })();
  return adminPromise;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const admin = await ensureAdmin();
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        "X-User-Id": admin,
        ...init?.headers,
      },
    });
  } catch {
    throw new Error(`backend unreachable at ${API_URL} — is uvicorn running?`);
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as { detail?: string };
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

// Media bytes need the same dev X-User-Id header as every other endpoint, but an
// <img src> can't set custom headers — components/AuthedImage.tsx fetches with this
// and renders a blob: URL instead.
export async function authHeaders(): Promise<Record<string, string>> {
  return { "X-User-Id": await ensureAdmin() };
}

export const mediaUrl = (proofId: string, mediaId: string) =>
  `${API_URL}/v1/proofs/${proofId}/media/${mediaId}`;

export const fetchStats = () => request<Stats>("/v1/review/stats");
export const fetchRecentProofs = () => request<ProofRow[]>("/v1/review/proofs?limit=200");
export const decideProof = (proofId: string, action: "approve" | "reject" | "resubmit") =>
  request<ProofRow>(`/v1/review/proofs/${proofId}/decision`, {
    method: "POST",
    body: JSON.stringify({ action, note: "via ops dashboard" }),
  });

export const fetchOpenDisputes = () => request<Dispute[]>("/v1/review/disputes");
export const resolveDispute = (disputeId: string, outcome: "uphold_proof" | "refund_poster") =>
  request<Dispute>(`/v1/review/disputes/${disputeId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ outcome, note: "via ops dashboard" }),
  });

export const fetchPendingKyb = () => request<KybRecord[]>("/v1/review/kyb");
export const decideKyb = (posterId: string, approve: boolean) =>
  request<KybRecord>(`/v1/review/kyb/${posterId}/decision`, {
    method: "POST",
    body: JSON.stringify({ approve, note: "via ops dashboard" }),
  });

export const fetchPendingKyc = () => request<KycRecord[]>("/v1/review/kyc");
export const decideKyc = (userId: string, approve: boolean) =>
  request<KycRecord>(`/v1/review/kyc/${userId}/decision`, {
    method: "POST",
    body: JSON.stringify({ approve, note: "via ops dashboard" }),
  });

export const fetchOpenSafetyReports = () =>
  request<SafetyReport[]>("/v1/review/safety-reports");
