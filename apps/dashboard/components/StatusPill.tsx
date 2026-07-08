// Status is never color-alone: every pill pairs the reserved status color with a
// text label (dataviz non-negotiable).
export const STATUS_META: Record<string, { label: string; color: string; dim: string }> = {
  accepted: { label: "Accepted", color: "var(--verified)", dim: "var(--verified-dim)" },
  in_validation: { label: "In review", color: "var(--warn)", dim: "var(--warn-dim)" },
  rejected: { label: "Rejected", color: "var(--danger)", dim: "var(--danger-dim)" },
  resubmit_requested: { label: "Retake asked", color: "var(--info)", dim: "var(--info-dim)" },
  submitted: { label: "Submitted", color: "var(--info)", dim: "var(--info-dim)" },
  ai_checked: { label: "Checked", color: "var(--info)", dim: "var(--info-dim)" },
};

export function statusMeta(status: string) {
  return (
    STATUS_META[status] ?? { label: status, color: "var(--sub)", dim: "var(--ink-700)" }
  );
}

export function StatusPill({ status }: { status: string }) {
  const meta = statusMeta(status);
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold"
      style={{ backgroundColor: meta.dim, color: meta.color }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: meta.color }} />
      {meta.label}
    </span>
  );
}
