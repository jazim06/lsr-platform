/** Fixed "now" so relative times render identically on server and client. */
export const DEMO_NOW = new Date("2026-10-29T10:00:00+05:30");

const TZ = "Asia/Kolkata";

const dateFmt = new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: TZ });
const dateTimeFmt = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: true,
  timeZone: TZ,
});
const timeFmt = new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", hour12: true, timeZone: TZ });
const inrFmt = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export function formatDate(value: string | Date) {
  return dateFmt.format(new Date(value));
}

export function formatDateTime(value: string | Date) {
  return dateTimeFmt.format(new Date(value));
}

export function formatTime(value: string | Date) {
  return timeFmt.format(new Date(value));
}

export function formatINR(value: number) {
  return inrFmt.format(value);
}

export function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatRelative(value: string | Date, now: Date = DEMO_NOW) {
  const diffMs = now.getTime() - new Date(value).getTime();
  const mins = Math.round(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days} d ago`;
  return formatDate(value);
}

export function daysUntil(value: string, now: Date = DEMO_NOW) {
  const target = new Date(`${value}T23:59:59+05:30`).getTime();
  return Math.ceil((target - now.getTime()) / 86_400_000);
}

export function initials(name: string) {
  return name
    .replace(/^Adv\.\s*/, "")
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}

/** Session-only timestamp for actions performed in the prototype. */
export function nowIso() {
  return new Date().toISOString();
}
