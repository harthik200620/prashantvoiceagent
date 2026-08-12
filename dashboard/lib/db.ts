import postgres from "postgres";

const url = process.env.DASHBOARD_DATABASE_URL || "";

/** Fixtures mode: explicit flag, or simply no DB configured (keyless dev/CI builds). */
export const demoMode = process.env.DASHBOARD_DEMO_DATA === "1" || !url;

let client: ReturnType<typeof postgres> | null = null;

export function sql() {
  if (!client) {
    client = postgres(url, {
      max: 4,
      // Supabase transaction pooler (port 6543 / Supavisor) breaks prepared statements
      prepare: !url.includes(":6543"),
      ssl: url.includes("supabase.") ? "require" : undefined,
    });
  }
  return client;
}
