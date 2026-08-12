export interface CallRow {
  id: string;
  client_name: string;
  agent_slug: string;
  room_name: string;
  direction: string;
  caller_number: string | null;
  started_at: string;
  duration_s: number | null;
  disposition: string | null;
  summary: string | null;
  cost_inr: number | null;
  cost_breakdown: Record<string, { unit: string; qty: number; inr: number }> | null;
  latency_metrics: Record<string, unknown> | null;
  provider_usage: Record<string, unknown> | null;
  recording_url: string | null;
  error: string | null;
}

export interface TranscriptRow {
  turn: number;
  role: string;
  text: string;
  ts: string;
}

export interface LeadRow {
  id: string;
  name: string | null;
  phone: string | null;
  intent: string | null;
  notes: string | null;
  status: string;
  created_at: string;
}

export interface BookingRow {
  id: string;
  code: string | null;
  customer_name: string;
  customer_phone: string | null;
  party_size: number;
  booking_date: string;
  booking_time: string;
  status: string;
  special_requests: string | null;
}

export interface MonthStats {
  minutes: number;
  cost_inr: number;
  billed_inr: number;
  calls: number;
}
