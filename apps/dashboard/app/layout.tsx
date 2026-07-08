import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "leaflet/dist/leaflet.css";
import "./globals.css";
import { Nav } from "@/components/Nav";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "PoRW Ops",
  description: "Verified field work — live operations",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <div className="flex min-h-screen">
          <aside className="flex w-56 shrink-0 flex-col gap-8 border-r border-ink-600 bg-ink-950 p-5">
            <div className="text-sm font-bold tracking-wide">
              <span className="text-verified">●</span> Proof-of-Real-World
              <div className="mt-1 text-xs font-medium tracking-[0.2em] text-faint">
                OPERATIONS
              </div>
            </div>
            <Nav />
          </aside>
          <main className="min-w-0 flex-1 p-8">{children}</main>
        </div>
      </body>
    </html>
  );
}
