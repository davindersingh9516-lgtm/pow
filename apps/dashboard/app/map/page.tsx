"use client";

import dynamic from "next/dynamic";

import { fetchRecentProofs } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

// Leaflet touches `window` — client-only by construction.
const LiveMap = dynamic(() => import("@/components/LiveMap"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full items-center justify-center rounded-xl border border-ink-600 bg-ink-800 text-sm text-faint">
      Loading map…
    </div>
  ),
});

export default function MapPage() {
  const { data: proofs, error } = usePoll(fetchRecentProofs, 4000);

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-4">
      <header className="flex items-baseline justify-between">
        <div>
          <h1 className="text-2xl font-bold">Live proof map</h1>
          <p className="mt-1 text-sm text-sub">
            Every attested capture, where it happened — as it happens.
          </p>
        </div>
        <span className="text-sm tabular-nums text-sub">
          {proofs ? `${proofs.length} proofs` : "…"}
        </span>
      </header>
      {error && (
        <p className="rounded-lg border border-danger-dim bg-danger-dim px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      <div className="min-h-0 flex-1">
        <LiveMap proofs={proofs ?? []} />
      </div>
    </div>
  );
}
