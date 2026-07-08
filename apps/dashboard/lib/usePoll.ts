"use client";

import { useCallback, useEffect, useState } from "react";

/** Poll a fetcher on an interval — the "live" in live dashboard. Pass a stable
 * (module-level) fetcher so the interval isn't reset every render. */
export function usePoll<T>(fetcher: () => Promise<T>, ms = 5000) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setData(await fetcher());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [fetcher]);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, ms);
    return () => clearInterval(id);
  }, [refresh, ms]);

  return { data, error, refresh };
}
