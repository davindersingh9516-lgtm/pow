// Hero-number form (dataviz choosing-a-form): a KPI is a stat tile, not a chart.
// Values wear text tokens; any status association comes from the labeled dot.
export function StatTile({
  label,
  value,
  dotColor,
}: {
  label: string;
  value: string;
  dotColor?: string;
}) {
  return (
    <div className="rounded-xl border border-ink-600 bg-ink-800 p-5">
      <div className="flex items-center gap-2 text-xs font-medium tracking-wide text-sub">
        {dotColor && (
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: dotColor }} />
        )}
        {label}
      </div>
      <div className="mt-2 text-3xl font-semibold tabular-nums text-paper">{value}</div>
    </div>
  );
}
