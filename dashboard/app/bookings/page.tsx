import { fetchBookings } from "@/lib/data";

export const dynamic = "force-dynamic";

const statusColors: Record<string, string> = {
  confirmed: "bg-emerald-100 text-emerald-800",
  tentative: "bg-amber-100 text-amber-800",
  cancelled: "bg-neutral-200 text-neutral-500",
  completed: "bg-neutral-200 text-neutral-600",
  no_show: "bg-red-100 text-red-700",
};

export default async function BookingsPage() {
  const bookings = await fetchBookings();
  const byDate = new Map<string, typeof bookings>();
  for (const b of bookings) {
    const list = byDate.get(b.booking_date) ?? [];
    list.push(b);
    byDate.set(b.booking_date, list);
  }

  return (
    <div>
      <h1 className="text-xl font-semibold">Bookings</h1>
      {[...byDate.entries()].map(([date, list]) => (
        <div key={date} className="mt-5">
          <h2 className="text-sm font-semibold text-neutral-600">
            {new Date(date + "T00:00:00").toLocaleDateString("en-IN", {
              weekday: "long",
              day: "2-digit",
              month: "short",
            })}
          </h2>
          <div className="mt-2 overflow-x-auto rounded-lg border border-neutral-200 bg-white">
            <table className="w-full text-sm">
              <tbody>
                {list
                  .sort((a, b) => a.booking_time.localeCompare(b.booking_time))
                  .map((b) => (
                    <tr key={b.id} className="border-b border-neutral-100 last:border-0">
                      <td className="w-20 px-3 py-2 font-mono text-xs">
                        {b.booking_time.slice(0, 5)}
                      </td>
                      <td className="px-3 py-2 font-medium">{b.customer_name}</td>
                      <td className="px-3 py-2">{b.party_size} guests</td>
                      <td className="px-3 py-2 font-mono text-xs">{b.code ?? "—"}</td>
                      <td className="px-3 py-2 font-mono text-xs">{b.customer_phone ?? "—"}</td>
                      <td className="px-3 py-2 text-neutral-500">{b.special_requests ?? ""}</td>
                      <td className="px-3 py-2">
                        <span
                          className={`rounded px-1.5 py-0.5 text-xs ${statusColors[b.status] ?? ""}`}
                        >
                          {b.status}
                        </span>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
      {bookings.length === 0 ? (
        <p className="mt-6 text-sm text-neutral-500">No upcoming bookings.</p>
      ) : null}
    </div>
  );
}
