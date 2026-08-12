import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Voice Agents — Dashboard",
  description: "Calls, bookings, leads and ₹ metering for the voice-agent platform",
};

const nav = [
  { href: "/calls", label: "Calls" },
  { href: "/bookings", label: "Bookings" },
  { href: "/leads", label: "Leads" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-neutral-200 bg-white">
          <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
            <Link href="/calls" className="text-sm font-semibold tracking-tight">
              🎙 Voice Agents
            </Link>
            <nav className="flex gap-4 text-sm text-neutral-600">
              {nav.map((n) => (
                <Link key={n.href} href={n.href} className="hover:text-neutral-900">
                  {n.label}
                </Link>
              ))}
            </nav>
            {process.env.DASHBOARD_DEMO_DATA === "1" || !process.env.DASHBOARD_DATABASE_URL ? (
              <span className="ml-auto rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800">
                demo data
              </span>
            ) : null}
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
