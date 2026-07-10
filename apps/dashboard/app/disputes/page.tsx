"use client";

import { useState } from "react";

import { StatusPill } from "@/components/StatusPill";
import { Dispute, fetchOpenDisputes, resolveDispute } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

function money(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export default function DisputesPage() {
  const { data: disputes, error, refresh } = usePoll(fetchOpenDisputes, 5000);
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const decide = async (id: string, outcome: "uphold_proof" | "refund_poster") => {
    setBusy(id);
    setActionError(null);
    try {
      await resolveDispute(id, outcome);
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
        <h1 className="text-2xl font-bold">Disputes</h1>
        <p className="mt-1 text-sm text-sub">
          Oldest first. Uphold keeps the payout and forfeits the poster&apos;s fee;
          refund reverses the payout (worker clawback) and returns the fee.
        </p>
        {(error ?? actionError) && (
          <p className="mt-2 rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
            {error ?? actionError}
          </p>
        )}
      </header>

      {disputes !== null && disputes.length === 0 && (
        <div className="rounded-xl border border-ink-600 bg-ink-800 p-10 text-center text-sm text-faint">
          No open disputes.
        </div>
      )}

      {(disputes ?? []).map((d: Dispute) => (
        <div
          key={d.id}
          className="flex flex-col gap-4 rounded-xl border border-ink-600 bg-ink-800 p-5"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className="font-semibold">Task {d.task_id.slice(0, 8)}…</div>
              <div className="mt-1 text-xs text-faint">
                opened {new Date(d.created_at).toLocaleString()} · fee {money(d.fee_cents)}
              </div>
            </div>
            <StatusPill status={d.status} />
          </div>
          <p className="rounded-lg bg-ink-700 p-3 text-sm text-paper">{d.reason}</p>
          <div className="flex gap-3">
            <button
              onClick={() => decide(d.id, "uphold_proof")}
              disabled={busy === d.id}
              className="rounded-lg bg-verified px-4 py-2 text-sm font-semibold text-ink-950 transition-opacity hover:opacity-85 disabled:opacity-50"
            >
              Uphold proof
            </button>
            <button
              onClick={() => decide(d.id, "refund_poster")}
              disabled={busy === d.id}
              className="rounded-lg border border-danger-dim px-4 py-2 text-sm font-semibold text-danger transition-colors hover:bg-danger-dim disabled:opacity-50"
            >
              Refund poster
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
