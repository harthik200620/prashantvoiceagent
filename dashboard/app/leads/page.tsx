import { fetchLeads } from "@/lib/data";
import { dt } from "@/lib/format";

export const dynamic = "force-dynamic";

const statusColors: Record<string, string> = {
  new: "bg-sky-100 text-sky-800",
  contacted: "bg-amber-100 text-amber-800",
  qualified: "bg-emerald-100 text-emerald-800",
  closed: "bg-neutral-200 text-neutral-600",
};

export default async function LeadsPage() {
  const leads = await fetchLeads();
  return (
    <div>
      <h1 className="text-xl font-semibold">Leads</h1>
      <div className="mt-4 overflow-x-auto rounded-lg border border-neutral-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-xs uppercase tracking-wide text-neutral-500">
            <tr>
              <th className="px-3 py-2">Created (IST)</th>
              <th className="px-3 py-2">Name</th>
              <th className="px-3 py-2">Phone</th>
              <th className="px-3 py-2">Intent</th>
              <th className="px-3 py-2">Notes</th>
              <th className="px-3 py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <tr key={l.id} className="border-b border-neutral-100 last:border-0">
                <td className="px-3 py-2">{dt(l.created_at)}</td>
                <td className="px-3 py-2">{l.name ?? "—"}</td>
                <td className="px-3 py-2 font-mono text-xs">{l.phone ?? "—"}</td>
                <td className="px-3 py-2">{l.intent ?? "—"}</td>
                <td className="px-3 py-2 text-neutral-500">{l.notes ?? ""}</td>
                <td className="px-3 py-2">
                  <span className={`rounded px-1.5 py-0.5 text-xs ${statusColors[l.status] ?? ""}`}>
                    {l.status}
                  </span>
                </td>
              </tr>
            ))}
            {leads.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-3 py-8 text-center text-neutral-500">
                  No leads yet.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
