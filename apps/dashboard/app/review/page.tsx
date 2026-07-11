"use client";

import { useState } from "react";

import { AuthedImage } from "@/components/AuthedImage";
import { Skeleton } from "@/components/Skeleton";
import { StatusPill } from "@/components/StatusPill";
import { decideProof, fetchRecentProofs, ProofRow } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const CHECK_LABEL: Record<string, string> = {
  gps_within_radius: "GPS geofence",
  duplicate_media: "Media unique",
  attestation_valid: "Attestation",
};

function Chip({ pass, label }: { pass: boolean; label: string }) {
  return (
    <span
      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        pass ? "bg-verified-dim text-verified" : "bg-warn-dim text-warn"
      }`}
    >
      {label}: {pass ? "PASS" : "FLAG"}
    </span>
  );
}

function CheckRow({ proof }: { proof: ProofRow }) {
  const travel = proof.ai_checks?.travel as
    | { checked?: boolean; impossible?: boolean }
    | undefined;
  const vision = proof.ai_checks?.vision as
    | { looks_genuine?: boolean; matches_task?: boolean }
    | undefined;
  return (
    <div className="flex flex-wrap gap-2">
      {Object.entries(CHECK_LABEL).map(([key, label]) => {
        const raw = proof.ai_checks?.[key];
        const pass = key === "duplicate_media" ? raw === false : raw === true;
        return <Chip key={key} pass={pass} label={label} />;
      })}
      {travel?.checked && <Chip pass={!travel.impossible} label="Travel speed" />}
      {vision && (
        <Chip
          pass={vision.looks_genuine === true && vision.matches_task === true}
          label="Vision"
        />
      )}
    </div>
  );
}

function FlagReasons({ proof }: { proof: ProofRow }) {
  const reasons = (proof.ai_checks?.flag_reasons as string[] | undefined) ?? [];
  if (reasons.length === 0) return null;
  return (
    <div className="rounded-lg border border-danger-dim bg-danger-dim/40 px-3 py-2 text-xs text-danger">
      <div className="font-semibold">Auto-flagged:</div>
      <ul className="mt-1 list-disc space-y-0.5 pl-4">
        {reasons.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
    </div>
  );
}

function isFlagged(p: ProofRow): boolean {
  return p.ai_checks?.all_passed === false;
}

export default function ReviewPage() {
  const { data: proofs, error, refresh } = usePoll(fetchRecentProofs, 4000);
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Flagged submissions surface first (the fraud-catch demo act shouldn't require
  // scrolling); otherwise oldest first, matching the API's own ordering — never
  // blind-reverse it (that previously contradicted the "oldest first" copy below).
  const queue = (proofs ?? [])
    .filter((p) => p.status === "in_validation")
    .sort((a, b) => {
      const rank = (p: ProofRow) => (isFlagged(p) ? 0 : 1);
      const byFlag = rank(a) - rank(b);
      if (byFlag !== 0) return byFlag;
      return new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
    });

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
          Flagged submissions surface first; otherwise oldest first — review SLA is a
          tracked KPI. Approve releases escrow instantly.
        </p>
        {(error ?? actionError) && (
          <p className="mt-2 rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
            {error ?? actionError}
          </p>
        )}
      </header>

      {proofs === null &&
        Array.from({ length: 2 }).map((_, i) => (
          <div
            key={i}
            className="flex flex-col gap-4 rounded-xl border border-ink-600 bg-ink-800 p-5"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1">
                <Skeleton className="h-4 w-48" />
                <Skeleton className="mt-2 h-3 w-64" />
              </div>
              <Skeleton className="h-16 w-16 rounded-lg" />
            </div>
            <Skeleton className="h-6 w-64 rounded-full" />
          </div>
        ))}

      {queue.length === 0 && proofs !== null && (
        <div className="rounded-xl border border-ink-600 bg-ink-800 p-10 text-center text-sm text-faint">
          Queue is clear. New submissions appear here automatically.
        </div>
      )}

      {queue.map((p) => {
        const flagged = isFlagged(p);
        return (
          <div
            key={p.id}
            className={`flex flex-col gap-4 rounded-xl border p-5 transition-colors ${
              flagged ? "border-danger bg-danger-dim/10" : "border-ink-600 bg-ink-800"
            }`}
          >
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 font-semibold">
                  {flagged && <span className="text-danger">⚑</span>}
                  {p.task_title ?? p.task_id}
                </div>
                <div className="mt-1 text-xs text-faint">
                  captured {new Date(p.captured_at).toLocaleString()} · media{" "}
                  {p.media.length}
                </div>
              </div>
              {p.media[0] && (
                <AuthedImage
                  proofId={p.id}
                  mediaId={p.media[0].id}
                  alt={`Proof capture for ${p.task_title ?? "task"}`}
                  className="h-16 w-16 shrink-0 rounded-lg border border-ink-600 object-cover"
                />
              )}
              <StatusPill status={p.status} />
            </div>
            <CheckRow proof={p} />
            <FlagReasons proof={p} />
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
        );
      })}
    </div>
  );
}
