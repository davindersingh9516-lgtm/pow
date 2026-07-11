"use client";

import { useEffect, useRef, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";

import { AuthedImage } from "@/components/AuthedImage";
import { ProofRow } from "@/lib/api";
import { statusMeta } from "@/components/StatusPill";

const DEFAULT_CENTER: [number, number] = [19.076, 72.8777]; // first metro: Mumbai

function Recenter({ proofs }: { proofs: ProofRow[] }) {
  const map = useMap();
  const lastId = useRef<string | null>(null);
  useEffect(() => {
    if (proofs.length === 0) return;
    const latest = proofs[0]; // API orders newest-first
    if (latest.id === lastId.current) return; // no new proof this tick — don't yank the view
    lastId.current = latest.id;
    map.flyTo([latest.lat, latest.lng], Math.max(map.getZoom(), 13), { duration: 0.8 });
  }, [map, proofs]);
  return null;
}

/** IDs that appeared since the previous poll tick — briefly pulsed so a new proof
 * arriving live is visible from across the room, not just a silently-added dot. */
function useFreshIds(proofs: ProofRow[]): Set<string> {
  const seen = useRef<Set<string> | null>(null);
  const [fresh, setFresh] = useState<Set<string>>(new Set());

  useEffect(() => {
    const currentIds = new Set(proofs.map((p) => p.id));
    if (seen.current === null) {
      seen.current = currentIds; // first load — nothing is "new", just already-there
      return;
    }
    const arrived = proofs.map((p) => p.id).filter((id) => !seen.current!.has(id));
    seen.current = currentIds;
    if (arrived.length === 0) return;
    setFresh(new Set(arrived));
    const t = setTimeout(() => setFresh(new Set()), 2500);
    return () => clearTimeout(t);
  }, [proofs]);

  return fresh;
}

const LEGEND: { status: string }[] = [
  { status: "accepted" },
  { status: "in_validation" },
  { status: "rejected" },
  { status: "resubmit_requested" },
];

export default function LiveMap({ proofs }: { proofs: ProofRow[] }) {
  const freshIds = useFreshIds(proofs);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-xl border border-ink-600">
      <MapContainer
        center={DEFAULT_CENTER}
        zoom={12}
        className="h-full w-full"
        scrollWheelZoom
      >
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
        />
        <Recenter proofs={proofs} />
        {proofs.map((p) => {
          const meta = statusMeta(p.status);
          const isFresh = freshIds.has(p.id);
          return (
            <CircleMarker
              key={p.id}
              center={[p.lat, p.lng]}
              radius={isFresh ? 14 : 9}
              pathOptions={{
                color: "var(--ink-950)", // 2px surface ring so overlapping marks separate
                weight: isFresh ? 3 : 2,
                fillColor: meta.color,
                fillOpacity: 0.9,
                className: isFresh ? "porw-pin-fresh" : undefined,
              }}
            >
              <Popup>
                <div className="flex gap-2">
                  {p.media[0] && (
                    <AuthedImage
                      proofId={p.id}
                      mediaId={p.media[0].id}
                      alt="Proof capture"
                      className="h-16 w-20 shrink-0 rounded object-cover"
                    />
                  )}
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold">
                      {p.task_title ?? "Task"}
                    </div>
                    <div className="text-xs">
                      {meta.label} · {new Date(p.captured_at).toLocaleTimeString()}
                    </div>
                  </div>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
      {/* Identity is never color-alone: fixed legend pairs each color with its label. */}
      <div className="absolute bottom-4 left-4 z-[1000] flex flex-col gap-1.5 rounded-lg border border-ink-600 bg-ink-950/90 p-3">
        {LEGEND.map(({ status }) => {
          const meta = statusMeta(status);
          return (
            <div key={status} className="flex items-center gap-2 text-xs text-sub">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: meta.color }}
              />
              {meta.label}
            </div>
          );
        })}
      </div>
    </div>
  );
}
