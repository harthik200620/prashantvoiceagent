import * as fixtures from "./fixtures";
import { demoMode, sql } from "./db";
import type { BookingRow, CallRow, LeadRow, MonthStats, TranscriptRow } from "./types";

export async function fetchCalls(limit = 100): Promise<CallRow[]> {
  if (demoMode) return fixtures.calls;
  const rows = await sql()`
    select calls.id, c.name as client_name, a.slug as agent_slug, calls.room_name,
           calls.direction, calls.caller_number, calls.started_at, calls.duration_s,
           calls.disposition, calls.summary, calls.cost_inr::float as cost_inr,
           calls.cost_breakdown, calls.latency_metrics, calls.provider_usage,
           calls.recording_url, calls.error
    from calls
    join clients c on c.id = calls.client_id
    join agents a on a.id = calls.agent_id
    order by calls.started_at desc
    limit ${limit}`;
  return rows as unknown as CallRow[];
}

export async function fetchCall(id: string): Promise<CallRow | null> {
  if (demoMode) return fixtures.calls.find((c) => c.id === id) ?? null;
  const rows = await sql()`
    select calls.id, c.name as client_name, a.slug as agent_slug, calls.room_name,
           calls.direction, calls.caller_number, calls.started_at, calls.duration_s,
           calls.disposition, calls.summary, calls.cost_inr::float as cost_inr,
           calls.cost_breakdown, calls.latency_metrics, calls.provider_usage,
           calls.recording_url, calls.error
    from calls
    join clients c on c.id = calls.client_id
    join agents a on a.id = calls.agent_id
    where calls.id = ${id}`;
  return (rows[0] as unknown as CallRow) ?? null;
}

export async function fetchTranscripts(callId: string): Promise<TranscriptRow[]> {
  if (demoMode) return fixtures.transcripts[callId] ?? [];
  const rows = await sql()`
    select turn, role, text, ts from transcripts
    where call_id = ${callId} order by turn`;
  return rows as unknown as TranscriptRow[];
}

export async function fetchLeads(): Promise<LeadRow[]> {
  if (demoMode) return fixtures.leads;
  const rows = await sql()`
    select id, name, phone, intent, notes, status, created_at
    from leads order by created_at desc limit 200`;
  return rows as unknown as LeadRow[];
}

export async function fetchBookings(): Promise<BookingRow[]> {
  if (demoMode) return fixtures.bookings;
  const rows = await sql()`
    select id, code, customer_name, customer_phone, party_size,
           booking_date::text as booking_date, booking_time::text as booking_time,
           status, special_requests
    from bookings
    where booking_date >= current_date - 1
    order by booking_date, booking_time limit 300`;
  return rows as unknown as BookingRow[];
}

export async function fetchMonthStats(): Promise<MonthStats> {
  if (demoMode) return fixtures.monthStats;
  const rows = await sql()`
    select count(*)::int as calls,
           coalesce(sum(calls.duration_s), 0)::float / 60 as minutes,
           coalesce(sum(calls.cost_inr), 0)::float as cost_inr,
           coalesce(sum((calls.duration_s::float / 60) * c.billing_rate_inr_per_min), 0)::float as billed_inr
    from calls join clients c on c.id = calls.client_id
    where calls.started_at >= date_trunc('month', now())`;
  const r = rows[0] as { calls: number; minutes: number; cost_inr: number; billed_inr: number };
  return { calls: r.calls, minutes: r.minutes, cost_inr: r.cost_inr, billed_inr: r.billed_inr };
}
