export const inr = (n: number | null | undefined) =>
  n == null ? "—" : `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export const dur = (s: number | null | undefined) => {
  if (s == null) return "—";
  const m = Math.floor(s / 60);
  const sec = Math.round(s % 60);
  return m ? `${m}m ${sec}s` : `${sec}s`;
};

export const dt = (iso: string | Date | null | undefined) => {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export const ms = (n: unknown) => (typeof n === "number" ? `${Math.round(n)} ms` : "—");

export const perMin = (cost: number, minutes: number) =>
  minutes > 0 ? `₹${(cost / minutes).toFixed(2)}/min` : "—";
