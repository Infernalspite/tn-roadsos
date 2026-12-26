/* Sending a report from this phone. With no signal it is kept and sent when the signal returns. */
import { usePrefs, useNotices, type Spot } from "../context/store";
import { UI } from "../data/i18n";
import { ApiError, sceneApi, type Observations } from "./api";

export type Sent = { kind: "sent"; id: string; merged: boolean } | { kind: "queued" } | { kind: "refused"; message: string };

/** `since` is when the person first pressed send: a retry keeps it, so an old report can expire. */
export async function sendReport(spot: Pick<Spot, "lat" | "lon">, seen: Observations = {}, since = Date.now()): Promise<Sent> {
  try {
    const { incident, token } = await sceneApi.report(spot.lat, spot.lon, seen);
    const prefs = usePrefs.getState();
    prefs.set({ reports: [{ id: incident.id, token, t: Date.now() / 1000, place: incident.place },
      ...prefs.reports.filter(r => r.id !== incident.id)].slice(0, 8) });
    return { kind: "sent", id: incident.id, merged: !!incident.merged };
  } catch (e) {
    const error = e as ApiError;
    if (error.status) return { kind: "refused", message: error.message };
    const prefs = usePrefs.getState();
    prefs.set({ queue: [...prefs.queue, { lat: spot.lat, lon: spot.lon, t: since, note: seen.note, injured: seen.injured }].slice(-3) });
    return { kind: "queued" };
  }
}

let flushing = false;
export async function flushQueue() {
  const { queue } = usePrefs.getState();
  if (flushing || !queue.length) return;
  flushing = true;
  try {
    const [first, ...rest] = queue;
    usePrefs.getState().set({ queue: rest });
    const words = UI[usePrefs.getState().lang];
    // A report older than an hour is history, not an emergency: drop it rather than send an
    // ambulance, and say so.
    if (Date.now() - first.t >= 3_600_000) {
      useNotices.getState().push({ tone: "warn", title: words.saved_old, body: words.saved_old_b });
    } else {
      const sent = await sendReport(first, { note: first.note, injured: first.injured }, first.t);
      if (sent.kind === "sent")
        useNotices.getState().push({ tone: "good", title: words.saved_sent, body: words.saved_sent_b, to: "/app/reports/" + sent.id });
    }
  } finally { flushing = false; }
}
