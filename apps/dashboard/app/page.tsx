"use client";

import { useEffect, useRef, useState } from "react";

import { Skeleton } from "@/components/Skeleton";
import { StatTile } from "@/components/StatTile";
import { StatusPill } from "@/components/StatusPill";
import { fetchRecentProofs, fetchStats } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

function money(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

function timeAgo(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.floor(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export default function Overview() {
  const { data: stats, error } = usePoll(fetchStats);
  const { data: proofs } = usePoll(fetchRecentProofs);

  // Briefly highlights the "Flagged by checks" tile when a new flag lands — the
  // fraud-catch demo act should be visible without staring at the number.
  const prevFlagged = useRef<number | null>(null);
  const [flagPulse, setFlagPulse] = useState(false);
  useEffect(() => {
    if (stats === null) return;
    if (prevFlagged.current !== null && stats.proofs_flagged > prevFlagged.current) {
      setFlagPulse(true);
      const t = setTimeout(() => setFlagPulse(false), 2500);
      prevFlagged.current = stats.proofs_flagged;
      return () => clearTimeout(t);
    }
    prevFlagged.current = stats.proofs_flagged;
  }, [stats]);

  return (
    <div className="flex max-w-5xl flex-col gap-8">
      <header>
        <h1 className="text-2xl font-bold">Overview</h1>
        <p className="mt-1 text-sm text-sub">
          Live operations — updates every 5 seconds.
        </p>
        {error && (
          <p className="mt-2 rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
      </header>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatTile
          label="Open tasks"
          value={String(stats?.open_tasks)}
          loading={stats === null}
        />
        <StatTile
          label="Awaiting review"
          value={String(stats?.proofs_in_validation)}
          dotColor="var(--warn)"
          loading={stats === null}
        />
        <StatTile
          label="Proofs accepted"
          value={String(stats?.proofs_accepted)}
          dotColor="var(--verified)"
          loading={stats === null}
        />
        <StatTile
          label="Flagged by checks"
          value={String(stats?.proofs_flagged)}
          dotColor="var(--danger)"
          loading={stats === null}
          pulse={flagPulse}
        />
        <StatTile
          label="Tasks paid"
          value={String(stats?.paid_tasks)}
          loading={stats === null}
        />
        <StatTile
          label="Escrow held"
          value={stats ? money(stats.escrow_held_cents) : ""}
          dotColor="var(--escrow)"
          loading={stats === null}
        />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold tracking-wide text-sub">RECENT PROOFS</h2>
        <div className="overflow-x-auto rounded-xl border border-ink-600 bg-ink-800">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-ink-600 text-xs text-faint">
              <tr>
                <th className="px-4 py-3 font-medium">Task</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Checks</th>
                <th className="px-4 py-3 font-medium">Captured</th>
              </tr>
            </thead>
            <tbody>
              {proofs === null &&
                Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i} className="border-b border-ink-700 last:border-0">
                    <td className="px-4 py-3">
                      <Skeleton className="h-4 w-32" />
                    </td>
                    <td className="px-4 py-3">
                      <Skeleton className="h-4 w-20" />
                    </td>
                    <td className="px-4 py-3">
                      <Skeleton className="h-4 w-16" />
                    </td>
                    <td className="px-4 py-3">
                      <Skeleton className="h-4 w-12" />
                    </td>
                  </tr>
                ))}
              {(proofs ?? []).slice(0, 12).map((p) => (
                <tr key={p.id} className="border-b border-ink-700 last:border-0">
                  <td className="max-w-xs truncate px-4 py-3">{p.task_title ?? p.task_id}</td>
                  <td className="px-4 py-3">
                    <StatusPill status={p.status} />
                  </td>
                  <td className="px-4 py-3 text-xs">
                    {p.ai_checks?.all_passed === true ? (
                      <span className="text-verified">✓ all passed</span>
                    ) : (
                      <span className="text-warn">⚑ flagged</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-sub">{timeAgo(p.created_at)}</td>
                </tr>
              ))}
              {proofs !== null && proofs.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-10 text-center text-sm text-faint">
                    No proofs yet — seed demo tasks and submit one from the worker app.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
