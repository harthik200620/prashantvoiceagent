import Link from "next/link";
import { fetchCalls, fetchMonthStats } from "@/lib/data";
import { dt, dur, inr, perMin } from "@/lib/format";

export const dynamic = "force-dynamic";

const dispositionColors: Record<string, string> = {
  booked: "bg-emerald-100 text-emerald-800",
  lead_captured: "bg-sky-100 text-sky-800",
  completed: "bg-neutral-200 text-neutral-700",
  transferred: "bg-violet-100 text-violet-800",
  transfer_requested: "bg-violet-100 text-violet-800",
  not_interested: "bg-orange-100 text-orange-800",
  no_response: "bg-neutral-100 text-neutral-500",
};

function Tile({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-4">
      <div className="text-xs uppercase tracking-wide text-neutral-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
      {sub ? <div className="mt-0.5 text-xs text-neutral-500">{sub}</div> : null}
    </div>
  );
}

export default async function CallsPage() {
  const [stats, calls] = await Promise.all([fetchMonthStats(), fetchCalls()]);
  const margin = stats.billed_inr > 0 ? (1 - stats.cost_inr / stats.billed_inr) * 100 : 0;

  return (
    <div>
      <h1 className="text-xl font-semibold">Calls</h1>
      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Tile
          label="Month minutes"
          value={stats.minutes.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
          sub={`${stats.calls} calls`}
        />
        <Tile
          label="Month cost"
          value={inr(stats.cost_inr)}
          sub={`${perMin(stats.cost_inr, stats.minutes)} vs ₹2 target`}
        />
        <Tile label="Month billed" value={inr(stats.billed_inr)} />
        <Tile label="Gross margin" value={`${margin.toFixed(0)}%`} />
      </div>

      <div className="mt-6 overflow-x-auto rounded-lg border border-neutral-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-xs uppercase tracking-wide text-neutral-500">
            <tr>
              <th className="px-3 py-2">When (IST)</th>
              <th className="px-3 py-2">Caller</th>
              <th className="px-3 py-2">Direction</th>
              <th className="px-3 py-2">Duration</th>
              <th className="px-3 py-2">Disposition</th>
              <th className="px-3 py-2 text-right">Cost</th>
              <th className="px-3 py-2 text-right">p50 e2e</th>
            </tr>
          </thead>
          <tbody>
            {calls.map((c) => {
              const e2e = (c.latency_metrics as Record<string, number> | null)?.e2e_ms_p50;
              return (
                <tr key={c.id} className="border-b border-neutral-100 last:border-0 hover:bg-neutral-50">
                  <td className="px-3 py-2">
                    <Link href={`/calls/${c.id}`} className="text-neutral-900 underline-offset-2 hover:underline">
                      {dt(c.started_at)}
                    </Link>
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{c.caller_number ?? c.room_name}</td>
                  <td className="px-3 py-2">{c.direction}</td>
                  <td className="px-3 py-2">{dur(c.duration_s)}</td>
                  <td className="px-3 py-2">
                    {c.disposition ? (
                      <span className={`rounded px-1.5 py-0.5 text-xs ${dispositionColors[c.disposition] ?? "bg-neutral-100 text-neutral-600"}`}>
                        {c.disposition}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">{inr(c.cost_inr)}</td>
                  <td className="px-3 py-2 text-right">{typeof e2e === "number" ? `${e2e} ms` : "—"}</td>
                </tr>
              );
            })}
            {calls.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-neutral-500">
                  No calls yet — run the console demo or make a test call.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
