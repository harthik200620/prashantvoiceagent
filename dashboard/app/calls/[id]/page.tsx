import Link from "next/link";
import { notFound } from "next/navigation";
import { fetchCall, fetchTranscripts } from "@/lib/data";
import { dt, dur, inr } from "@/lib/format";

export const dynamic = "force-dynamic";

const LATENCY_LABELS: [string, string][] = [
  ["eou_ms_p50", "EOU"],
  ["stt_ms_p50", "STT final"],
  ["llm_ttft_ms_p50", "LLM TTFT"],
  ["tts_ttfb_ms_p50", "TTS TTFB"],
  ["e2e_ms_p50", "e2e p50"],
  ["e2e_ms_max", "e2e max"],
];

export default async function CallDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const call = await fetchCall(id);
  if (!call) notFound();
  const transcript = await fetchTranscripts(id);
  const latency = (call.latency_metrics ?? {}) as Record<string, number>;
  const breakdown = call.cost_breakdown ?? {};

  return (
    <div>
      <Link href="/calls" className="text-sm text-neutral-500 hover:text-neutral-900">
        ← All calls
      </Link>
      <h1 className="mt-1 text-xl font-semibold">
        {call.caller_number ?? call.room_name}{" "}
        <span className="text-sm font-normal text-neutral-500">
          {dt(call.started_at)} · {dur(call.duration_s)} · {call.direction}
        </span>
      </h1>

      {call.summary ? (
        <p className="mt-3 max-w-3xl rounded-lg border border-neutral-200 bg-white p-4 text-sm">
          {call.summary}
        </p>
      ) : null}

      <div className="mt-4 flex flex-wrap gap-2">
        {LATENCY_LABELS.map(([key, label]) =>
          typeof latency[key] === "number" ? (
            <span key={key} className="rounded bg-neutral-100 px-2 py-1 text-xs text-neutral-700">
              {label}: <b>{latency[key]} ms</b>
            </span>
          ) : null,
        )}
        {typeof latency.turns === "number" ? (
          <span className="rounded bg-neutral-100 px-2 py-1 text-xs text-neutral-700">
            turns: <b>{latency.turns}</b>
          </span>
        ) : null}
        {call.recording_url ? (
          <span className="rounded bg-neutral-100 px-2 py-1 text-xs">🎧 {call.recording_url}</span>
        ) : null}
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wide text-neutral-500">
            Cost — {inr(call.cost_inr)}
          </h2>
          <table className="mt-2 w-full rounded-lg border border-neutral-200 bg-white text-sm">
            <tbody>
              {Object.entries(breakdown).map(([line, d]) => (
                <tr key={line} className="border-b border-neutral-100 last:border-0">
                  <td className="px-3 py-1.5 font-mono text-xs">{line}</td>
                  <td className="px-3 py-1.5 text-right text-xs text-neutral-500">
                    {d.qty} {d.unit}
                  </td>
                  <td className="px-3 py-1.5 text-right">{inr(d.inr)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wide text-neutral-500">
            Transcript
          </h2>
          <div className="mt-2 flex flex-col gap-2">
            {transcript.map((t) => (
              <div
                key={t.turn}
                className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                  t.role === "assistant"
                    ? "self-start border border-neutral-200 bg-white"
                    : "self-end bg-neutral-900 text-white"
                }`}
              >
                {t.text}
              </div>
            ))}
            {transcript.length === 0 ? (
              <p className="text-sm text-neutral-500">No transcript rows.</p>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
