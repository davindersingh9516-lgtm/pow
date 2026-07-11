"use client";

import { useEffect, useState } from "react";

import { authHeaders, mediaUrl } from "@/lib/api";

/** Fetches a proof's actual captured photo with the dev auth header (an <img src>
 * can't send custom headers) and renders it as a blob: URL. Without this, reviewers
 * approve proofs blind — see DEMO-READINESS-PLAN.md §2.1. */
export function AuthedImage({
  proofId,
  mediaId,
  alt,
  className,
}: {
  proofId: string;
  mediaId: string;
  alt: string;
  className?: string;
}) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    (async () => {
      try {
        const headers = await authHeaders();
        const res = await fetch(mediaUrl(proofId, mediaId), { headers });
        if (!res.ok || cancelled) return;
        const blob = await res.blob();
        objectUrl = URL.createObjectURL(blob);
        if (!cancelled) setSrc(objectUrl);
      } catch {
        // Thumbnail is a nice-to-have — a failed fetch just keeps the skeleton.
      }
    })();
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [proofId, mediaId]);

  if (!src) {
    return <div className={`animate-pulse bg-ink-700 ${className ?? ""}`} />;
  }
  // eslint-disable-next-line @next/next/no-img-element -- blob: URLs bypass next/image's loader
  return <img src={src} alt={alt} className={className} />;
}
