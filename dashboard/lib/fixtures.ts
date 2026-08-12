/** Demo rows rendered when DASHBOARD_DEMO_DATA=1 or no DASHBOARD_DATABASE_URL —
 * keeps `npm run build` and first-run dev fully keyless. Shapes mirror finalize.py output. */

import type { BookingRow, CallRow, LeadRow, MonthStats, TranscriptRow } from "./types";

const today = new Date();
const iso = (daysAgo: number, h: number, m: number) => {
  const d = new Date(today);
  d.setDate(d.getDate() - daysAgo);
  d.setHours(h, m, 0, 0);
  return d.toISOString();
};
const inDays = (days: number) => {
  const d = new Date(today);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};

export const calls: CallRow[] = [
  {
    id: "demo-1",
    client_name: "Spice Route",
    agent_slug: "reception",
    room_name: "call-+919876543210_a1b2",
    direction: "inbound",
    caller_number: "+919876543210",
    started_at: iso(0, 19, 42),
    duration_s: 148,
    disposition: "booked",
    summary:
      "Caller asked for paneer options and prices, then booked a table for 4 on Friday 8 PM under the name Rahul. Booking code SR-7K2M was read back and confirmed.",
    cost_inr: 3.86,
    cost_breakdown: {
      "sarvam/saarika:v2.5": { unit: "audio_minute", qty: 2.47, inr: 1.23 },
      "google/gemini-2.5-flash-lite": { unit: "tokens", qty: 21400, inr: 0.31 },
      "inworld/inworld-tts-1.5-mini": { unit: "characters", qty: 1240, inr: 0.55 },
      "telephony/plivo": { unit: "minute", qty: 2.47, inr: 1.48 },
      "infra/self": { unit: "minute", qty: 2.47, inr: 0.25 },
    },
    latency_metrics: {
      turns: 9,
      eou_ms_p50: 410,
      stt_ms_p50: 190,
      llm_ttft_ms_p50: 310,
      tts_ttfb_ms_p50: 240,
      e2e_ms_p50: 870,
      e2e_ms_max: 1310,
    },
    provider_usage: {},
    recording_url: null,
    error: null,
  },
  {
    id: "demo-2",
    client_name: "Spice Route",
    agent_slug: "reception",
    room_name: "call-+918800112233_c3d4",
    direction: "inbound",
    caller_number: "+918800112233",
    started_at: iso(0, 13, 5),
    duration_s: 92,
    disposition: "lead_captured",
    summary:
      "Caller wanted a Saturday 7:30 PM table for 6; the slot was full. Offered 7:00 and 9:00 PM; caller chose the waitlist. Lead saved for callback.",
    cost_inr: 2.41,
    cost_breakdown: {
      "sarvam/saarika:v2.5": { unit: "audio_minute", qty: 1.53, inr: 0.77 },
      "google/gemini-2.5-flash-lite": { unit: "tokens", qty: 14100, inr: 0.2 },
      "inworld/inworld-tts-1.5-mini": { unit: "characters", qty: 730, inr: 0.32 },
      "telephony/plivo": { unit: "minute", qty: 1.53, inr: 0.92 },
      "infra/self": { unit: "minute", qty: 1.53, inr: 0.15 },
    },
    latency_metrics: { turns: 6, e2e_ms_p50: 910, e2e_ms_max: 1480 },
    provider_usage: {},
    recording_url: null,
    error: null,
  },
  {
    id: "demo-3",
    client_name: "Spice Route",
    agent_slug: "reception",
    room_name: "console",
    direction: "console",
    caller_number: null,
    started_at: iso(1, 17, 20),
    duration_s: 63,
    disposition: "completed",
    summary: "Keyless console demo call with mock providers: menu question answered from the KB.",
    cost_inr: 0.11,
    cost_breakdown: {
      "mock/mock-llm": { unit: "tokens", qty: 2400, inr: 0.05 },
      "mock/mock-tts": { unit: "characters", qty: 140, inr: 0.06 },
    },
    latency_metrics: { turns: 4, e2e_ms_p50: 120, e2e_ms_max: 240 },
    provider_usage: {},
    recording_url: null,
    error: null,
  },
  {
    id: "demo-4",
    client_name: "Spice Route",
    agent_slug: "reception",
    room_name: "call-+917700998877_e5f6",
    direction: "inbound",
    caller_number: "+917700998877",
    started_at: iso(1, 20, 55),
    duration_s: 41,
    disposition: "transferred",
    summary: "Caller asked about a private event for 25 guests and was transferred to the team.",
    cost_inr: 1.12,
    cost_breakdown: {
      "telephony/plivo": { unit: "minute", qty: 0.68, inr: 0.41 },
      "sarvam/saarika:v2.5": { unit: "audio_minute", qty: 0.68, inr: 0.34 },
    },
    latency_metrics: { turns: 3, e2e_ms_p50: 840, e2e_ms_max: 990 },
    provider_usage: {},
    recording_url: null,
    error: null,
  },
];

export const transcripts: Record<string, TranscriptRow[]> = {
  "demo-1": [
    { turn: 0, role: "assistant", text: "Namaste! Main Spice Route ki AI assistant Ananya bol rahi hoon. Table booking ya menu ke baare mein kya madad kar sakti hoon?", ts: iso(0, 19, 42) },
    { turn: 1, role: "user", text: "Haan, aapke paas paneer mein kya options hain?", ts: iso(0, 19, 42) },
    { turn: 2, role: "assistant", text: "Ji, Paneer Tikka teen sau bees rupaye ka hai aur Palak Paneer teen sau chaalees ka. Kuch aur bataun?", ts: iso(0, 19, 43) },
    { turn: 3, role: "user", text: "Friday raat 8 baje, chaar log ke liye table book kar do.", ts: iso(0, 19, 43) },
    { turn: 4, role: "assistant", text: "Sure! Aapka naam aur phone number bata dijiye booking confirm karne ke liye.", ts: iso(0, 19, 43) },
    { turn: 5, role: "user", text: "Rahul, nau aath saat chhe paanch chaar teen do ek zero.", ts: iso(0, 19, 44) },
    { turn: 6, role: "assistant", text: "Book ho gaya! Code hai S R seven K two M — Friday raat aath baje, chaar guests. Dhanyavaad!", ts: iso(0, 19, 44) },
  ],
};

export const leads: LeadRow[] = [
  { id: "lead-1", name: "Meera", phone: "9812345678", intent: `waitlist ${inDays(3)} 19:30`, notes: null, status: "new", created_at: iso(0, 13, 6) },
  { id: "lead-2", name: "Arjun Kapoor", phone: "9700112233", intent: "large party 25 guests", notes: "corporate dinner, needs mezzanine", status: "contacted", created_at: iso(1, 20, 56) },
  { id: "lead-3", name: "Fatima", phone: "9611998877", intent: "callback — Jain menu options", notes: null, status: "new", created_at: iso(2, 12, 30) },
];

export const bookings: BookingRow[] = [
  { id: "b-1", code: "SR-7K2M", customer_name: "Rahul", customer_phone: "9876543210", party_size: 4, booking_date: inDays(2), booking_time: "20:00", status: "confirmed", special_requests: null },
  { id: "b-2", code: "SR-Q9TF", customer_name: "Sharma", customer_phone: "9876500001", party_size: 8, booking_date: inDays(2), booking_time: "19:30", status: "confirmed", special_requests: "birthday dessert" },
  { id: "b-3", code: "SR-M4XW", customer_name: "Iyer", customer_phone: "9876500002", party_size: 7, booking_date: inDays(2), booking_time: "19:45", status: "confirmed", special_requests: null },
  { id: "b-4", code: "SR-2ZKP", customer_name: "Mehta", customer_phone: "9876500004", party_size: 12, booking_date: inDays(3), booking_time: "19:30", status: "confirmed", special_requests: "window table" },
  { id: "b-5", code: "SR-8HQD", customer_name: "Nair", customer_phone: "9876500008", party_size: 4, booking_date: inDays(1), booking_time: "13:00", status: "tentative", special_requests: null },
];

export const monthStats: MonthStats = {
  minutes: 412.6,
  cost_inr: 668.4,
  billed_inr: 1237.8,
  calls: 173,
};
