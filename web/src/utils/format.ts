import type { Category, Door, Incident, Priority, Status } from "../services/types";

export const clock = (t: number) => new Date(t * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
export const day = (t: number) => new Date(t * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
export const whole = (minutes: number) => Math.max(1, Math.round(minutes));
export const minutesText = (door: Door) => `${whole(door.minutes)} min ${door.source === "road" ? "by road" : "(estimate)"}`;
export const duration = (seconds: number | null | undefined) =>
  seconds === null || seconds === undefined ? "–" : seconds < 90 ? `${Math.round(seconds)} s` : `${Math.round(seconds / 60)} min`;
export function ago(t: number) {
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : day(t);
}

export const OPEN: Status[] = ["alert", "confirmed", "asking", "accepted", "no_hospital"];
export const STATUS: Record<Status, string> = {
  alert: "Needs checking", confirmed: "Waiting for answers", asking: "Asking hospital", accepted: "Hospital accepted",
  arrived: "Arrived", rejected: "False alarm", no_hospital: "Call 108",
};
export const PRIORITY: Record<Priority, string> = { high: "High", medium: "Medium", low: "Low" };
export const CATEGORY: Record<Category, string> = { airway_bleeding: "Breathing or bleeding", head: "Head injury", fracture: "Broken bone", unsure: "Not sure" };
export const SOURCE: Record<string, string> = { bystander: "Public report", camera: "CCTV camera", highway_camera: "Highway camera", "112": "112 call" };
export const EVENT: Record<string, [string, "danger" | "warn" | "good" | "accent" | "muted"]> = {
  reported: ["Alert received", "danger"], also_reported: ["Another report", "danger"], confirmed: ["Confirmed", "warn"],
  rejected: ["Set aside as false", "muted"], ambulance: ["Ambulance sent", "warn"], questions: ["Injury noted", "warn"],
  asked: ["Hospital asked", "warn"], accepted: ["Hospital accepted", "good"], cannot_take: ["Hospital cannot take", "danger"],
  no_hospital: ["No hospital left", "danger"], turned_away: ["Turned away at the gate", "danger"],
  claim_confirmed: ["Claim confirmed", "danger"], claim_dismissed: ["Claim not confirmed", "muted"],
  coming: ["Coming by own vehicle", "accent"], recording: ["Recording received", "muted"], arrived: ["Arrived", "good"],
  merged: ["Reports merged", "accent"], seen: ["Hospital has seen it", "accent"],
};
export const STAGE: Record<string, string> = {
  on_way: "On the way to the spot", at_scene: "At the spot", to_hospital: "Taking them to hospital",
  at_hospital: "At the hospital", stood_down: "Called back", free: "Free",
};
export const claimPending = (i: Incident) => i.turned_away.some(c => c.state === "pending");
export const needsPerson = (i: Incident) => OPEN.includes(i.status) && (i.status === "alert" || i.status === "no_hospital" || claimPending(i));
export const statusOf = (i: Incident) => (i.status === "rejected" && i.merged_into ? `Merged into ${i.merged_into}` : STATUS[i.status]);
export type SemTone = "danger" | "warn" | "good" | "accent" | "muted";
export const toneOf = (i: Incident): SemTone =>
  !OPEN.includes(i.status) ? (i.status === "arrived" ? "good" : "muted")
    : i.status === "accepted" ? "good" : needsPerson(i) || i.priority === "high" ? "danger" : "warn";
export const TONE_VAR: Record<SemTone, string> = { danger: "var(--danger)", warn: "var(--warn)", good: "var(--ok)", accent: "var(--accent)", muted: "var(--muted)" };
