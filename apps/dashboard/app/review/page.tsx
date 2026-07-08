"use client";

import { useState } from "react";

import { StatusPill } from "@/components/StatusPill";
import { decideProof, fetchRecentProofs, ProofRow } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const CHECK_LABEL: Record<string, string> = {
  gps_within_radius: "GPS geofence",
  duplicate_media: "Media unique",
  attestation_valid: "Attestation",
};

function CheckRow({ proof }: { proof: ProofRow }) {
  return (
    <div className="flex flex-wrap gap-2">
      {Object.entries(CHECK_LABEL).map(([key, label]) => {
        const raw = proof.ai_checks?.[key];
        const pass = key === "duplicate_media" ? raw === false : raw === true;
        return (
          <span
            key={key}
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              pass ? "bg-verified-dim text-verified" : "bg-warn-dim text-warn"
            }`}
          >
            {label}: {pass ? "PASS" : "FLAG"}
          </span>
        );
      })}
    </div>
  );
}

export default function ReviewPage() {
  const { data: proofs, error, refresh } = usePoll(fetchRecentProofs, 4000);
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const queue = (proofs ?? []).filter((p) => p.status === "in_validation");

  const decide = async (proofId: string, action: "approve" | "reject" | "resubmit") => {
    setBusy(proofId);
    setActionError(null);
    try {
      await decideProof(proofId, action);
      await refresh();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <header>
        <h1 className="text-2xl font-bold">Review queue</h1>
        <p className="mt-1 text-sm text-sub">
          Oldest first — review SLA is a tracked KPI. Approve releases escrow instantly.
        </p>
        {(error ?? actionError) && (
          <p className="mt-2 rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
            {error ?? actionError}
          </p>
        )}
      </header>

      {queue.length === 0 && proofs !== null && (
        <div className="rounded-xl border border-ink-600 bg-ink-800 p-10 text-center text-sm text-faint">
          Queue is clear. New submissions appear here automatically.
        </div>
      )}

      {[...queue].reverse().map((p) => (
        <div
          key={p.id}
          className="flex flex-col gap-4 rounded-xl border border-ink-600 bg-ink-800 p-5"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className="font-semibold">{p.task_title ?? p.task_id}</div>
              <div className="mt-1 text-xs text-faint">
                captured {new Date(p.captured_at).toLocaleString()} · media{" "}
                {p.media.length} · sha {p.media[0]?.sha256.slice(0, 12)}…
              </div>
            </div>
            <StatusPill status={p.status} />
          </div>
          <CheckRow proof={p} />
          <div className="flex gap-3">
            <button
              onClick={() => decide(p.id, "approve")}
              disabled={busy === p.id}
              className="rounded-lg bg-verified px-4 py-2 text-sm font-semibold text-ink-950 transition-opacity hover:opacity-85 disabled:opacity-50"
            >
              Approve &amp; pay
            </button>
            <button
              onClick={() => decide(p.id, "resubmit")}
              disabled={busy === p.id}
              className="rounded-lg border border-ink-600 px-4 py-2 text-sm font-semibold text-paper transition-colors hover:bg-ink-700 disabled:opacity-50"
            >
              Request retake
            </button>
            <button
              onClick={() => decide(p.id, "reject")}
              disabled={busy === p.id}
              className="rounded-lg border border-danger-dim px-4 py-2 text-sm font-semibold text-danger transition-colors hover:bg-danger-dim disabled:opacity-50"
            >
              Reject
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
