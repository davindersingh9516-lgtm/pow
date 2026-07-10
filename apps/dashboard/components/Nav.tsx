"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Overview" },
  { href: "/map", label: "Live proof map" },
  { href: "/review", label: "Review queue" },
  { href: "/disputes", label: "Disputes" },
  { href: "/compliance", label: "KYB / KYC / Safety" },
];

export function Nav() {
  const pathname = usePathname();
  return (
    <nav className="flex flex-col gap-1">
      {LINKS.map(({ href, label }) => {
        const active = pathname === href;
        return (
          <Link
            key={href}
            href={href}
            className={`rounded-lg px-3 py-2 text-sm transition-colors ${
              active
                ? "bg-ink-700 font-semibold text-paper"
                : "text-sub hover:bg-ink-800 hover:text-paper"
            }`}
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
