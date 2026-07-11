// Hero-number form (dataviz choosing-a-form): a KPI is a stat tile, not a chart.
// Values wear text tokens; any status association comes from the labeled dot.
export function StatTile({
  label,
  value,
  dotColor,
  loading,
  pulse,
}: {
  label: string;
  value: string;
  dotColor?: string;
  /** First paint, before the first poll resolves — shows a shimmer instead of "—". */
  loading?: boolean;
  /** Briefly highlights the tile when its value just increased (e.g. a new flag). */
  pulse?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border p-5 transition-colors duration-500 ${
        pulse ? "border-danger bg-danger-dim/30" : "border-ink-600 bg-ink-800"
      }`}
    >
      <div className="flex items-center gap-2 text-xs font-medium tracking-wide text-sub">
        {dotColor && (
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: dotColor }} />
        )}
        {label}
      </div>
      {loading ? (
        <div className="mt-3 h-8 w-16 animate-pulse rounded-md bg-ink-700" />
      ) : (
        <div className="mt-2 text-3xl font-semibold tabular-nums text-paper">{value}</div>
      )}
    </div>
  );
}
