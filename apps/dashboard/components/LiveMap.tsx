"use client";

import { useEffect } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";

import { ProofRow } from "@/lib/api";
import { statusMeta } from "@/components/StatusPill";

const DEFAULT_CENTER: [number, number] = [19.076, 72.8777]; // first metro: Mumbai

function Recenter({ proofs }: { proofs: ProofRow[] }) {
  const map = useMap();
  useEffect(() => {
    if (proofs.length === 0) return;
    const latest = proofs[0];
    map.setView([latest.lat, latest.lng], Math.max(map.getZoom(), 12));
  }, [map, proofs.length]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

const LEGEND: { status: string }[] = [
  { status: "accepted" },
  { status: "in_validation" },
  { status: "rejected" },
  { status: "resubmit_requested" },
];

export default function LiveMap({ proofs }: { proofs: ProofRow[] }) {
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
          return (
            <CircleMarker
              key={p.id}
              center={[p.lat, p.lng]}
              radius={9}
              pathOptions={{
                color: "var(--ink-950)", // 2px surface ring so overlapping marks separate
                weight: 2,
                fillColor: meta.color,
                fillOpacity: 0.9,
              }}
            >
              <Popup>
                <div className="text-sm font-semibold">{p.task_title ?? "Task"}</div>
                <div className="text-xs">
                  {meta.label} · {new Date(p.captured_at).toLocaleTimeString()}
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
