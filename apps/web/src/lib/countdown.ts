export type TimeLeft =
  | { kind: "days"; days: number; hours: number }
  | { kind: "hours"; hours: number; minutes: number }
  | { kind: "closed" };

export function timeLeft(cutoffAt: string, nowMs: number): TimeLeft {
  const minutes = Math.floor((Date.parse(cutoffAt) - nowMs) / 60_000);
  if (minutes < 0) return { kind: "closed" };
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  return days > 0 ? { kind: "days", days, hours } : { kind: "hours", hours, minutes: minutes % 60 };
}
