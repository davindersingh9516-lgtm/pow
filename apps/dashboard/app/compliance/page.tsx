"use client";

import { useState } from "react";

import {
  KybRecord,
  KycRecord,
  SafetyReport,
  decideKyb,
  decideKyc,
  fetchOpenSafetyReports,
  fetchPendingKyb,
  fetchPendingKyc,
} from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

function Section({ title, hint, children }: { title: string; hint: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <div>
        <h2 className="text-lg font-bold">{title}</h2>
        <p className="text-sm text-sub">{hint}</p>
      </div>
      {children}
    </section>
  );
}

function DecisionButtons({
  busy,
  onApprove,
  onReject,
}: {
  busy: boolean;
  onApprove: () => void;
  onReject: () => void;
}) {
  return (
    <div className="flex gap-3">
      <button
        onClick={onApprove}
        disabled={busy}
        className="rounded-lg bg-verified px-4 py-2 text-sm font-semibold text-ink-950 transition-opacity hover:opacity-85 disabled:opacity-50"
      >
        Approve
      </button>
      <button
        onClick={onReject}
        disabled={busy}
        className="rounded-lg border border-danger-dim px-4 py-2 text-sm font-semibold text-danger transition-colors hover:bg-danger-dim disabled:opacity-50"
      >
        Reject
      </button>
    </div>
  );
}

export default function CompliancePage() {
  const { data: kyb, refresh: refreshKyb } = usePoll(fetchPendingKyb, 8000);
  const { data: kyc, refresh: refreshKyc } = usePoll(fetchPendingKyc, 8000);
  const { data: reports } = usePoll(fetchOpenSafetyReports, 8000);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runKyb = async (userId: string, approve: boolean) => {
    setBusy(userId);
    setError(null);
    try {
      await decideKyb(userId, approve);
      await refreshKyb();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  const runKyc = async (userId: string, approve: boolean) => {
    setBusy(userId);
    setError(null);
    try {
      await decideKyc(userId, approve);
      await refreshKyc();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <header>
        <h1 className="text-2xl font-bold">KYB / KYC / Safety</h1>
        <p className="mt-1 text-sm text-sub">
          Poster business verification, worker identity verification (gates
          withdrawal), and open panic/report tickets.
        </p>
        {error && (
          <p className="mt-2 rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
      </header>

      <Section title="Pending KYB (posters)" hint="Gates publishing tasks above $20.">
        {kyb !== null && kyb.length === 0 && (
          <div className="rounded-xl border border-ink-600 bg-ink-800 p-6 text-center text-sm text-faint">
            Nothing pending.
          </div>
        )}
        {(kyb ?? []).map((r: KybRecord) => (
          <div
            key={r.user_id}
            className="flex items-center justify-between gap-4 rounded-xl border border-ink-600 bg-ink-800 p-4"
          >
            <div>
              <div className="font-semibold">{r.org_name}</div>
              <div className="text-xs text-faint">
                submitted {new Date(r.submitted_at).toLocaleString()}
              </div>
            </div>
            <DecisionButtons
              busy={busy === r.user_id}
              onApprove={() => runKyb(r.user_id, true)}
              onReject={() => runKyb(r.user_id, false)}
            />
          </div>
        ))}
      </Section>

      <Section title="Pending KYC (workers)" hint="Gates first withdrawal.">
        {kyc !== null && kyc.length === 0 && (
          <div className="rounded-xl border border-ink-600 bg-ink-800 p-6 text-center text-sm text-faint">
            Nothing pending.
          </div>
        )}
        {(kyc ?? []).map((r: KycRecord) => (
          <div
            key={r.user_id}
            className="flex items-center justify-between gap-4 rounded-xl border border-ink-600 bg-ink-800 p-4"
          >
            <div>
              <div className="font-semibold">{r.full_name}</div>
              <div className="text-xs text-faint">
                {r.id_document_type} · {r.id_document_reference} · submitted{" "}
                {new Date(r.submitted_at).toLocaleString()}
              </div>
            </div>
            <DecisionButtons
              busy={busy === r.user_id}
              onApprove={() => runKyc(r.user_id, true)}
              onReject={() => runKyc(r.user_id, false)}
            />
          </div>
        ))}
      </Section>

      <Section title="Open safety reports" hint="Worker panic/report submissions.">
        {reports !== null && reports.length === 0 && (
          <div className="rounded-xl border border-ink-600 bg-ink-800 p-6 text-center text-sm text-faint">
            No open reports.
          </div>
        )}
        {(reports ?? []).map((r: SafetyReport) => (
          <div key={r.id} className="rounded-xl border border-danger-dim bg-ink-800 p-4">
            <div className="flex items-center justify-between">
              <span className="rounded-full bg-danger-dim px-2.5 py-0.5 text-xs font-semibold text-danger">
                {r.category.replace(/_/g, " ")}
              </span>
              <span className="text-xs text-faint">
                {new Date(r.created_at).toLocaleString()}
              </span>
            </div>
            <p className="mt-2 text-sm text-paper">{r.details}</p>
          </div>
        ))}
      </Section>
    </div>
  );
}
