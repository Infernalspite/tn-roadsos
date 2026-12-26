/* Pins for the operations map. */
import type { Incident, StaffState } from "../../services/types";
import { needsPerson, OPEN, toneOf, TONE_VAR } from "../../utils/format";
import type { Line, Pin } from "./RoadMap";

export function incidentPins(incidents: Incident[], picked: string | null, onPick: (id: string) => void): Pin[] {
  return incidents.filter(i => OPEN.includes(i.status) || i.id === picked).map(i => ({
    id: i.id, lat: i.lat, lon: i.lon, kind: "accident", label: `${i.id} · ${i.place}`, tone: TONE_VAR[toneOf(i)],
    size: i.priority === "high" ? 38 : 32, pulse: needsPerson(i), picked: i.id === picked, top: true, onClick: () => onPick(i.id),
  }));
}

export const fleetPins = (state: StaffState, busyOnly: boolean): Pin[] =>
  state.ambulances.filter(a => !busyOnly || a.busy).map(a => ({
    id: a.id, lat: a.lat, lon: a.lon, kind: "ambulance", label: `${a.name} (simulated, ${a.busy ? "busy" : "free"})`,
    soft: !a.busy, size: a.busy ? 30 : 22, glide: a.busy,
  }));

export const cameraPins = (state: StaffState, onPick?: (id: string) => void): Pin[] =>
  state.cameras.map(c => ({ id: "cam-" + c.id, lat: c.lat, lon: c.lon, kind: "camera", label: c.name, size: 28, onClick: onPick ? () => onPick(c.id) : undefined }));

/* The road to the hospital of the chosen incident, and the hospital and any vehicle coming by itself. */
export function incidentExtras(i: Incident | undefined): { pins: Pin[]; lines: Line[] } {
  const pins: Pin[] = [], lines: Line[] = [];
  if (!i || !OPEN.includes(i.status)) return { pins, lines };
  if (i.asking) {
    pins.push({ id: "door-" + i.id, lat: i.asking.lat, lon: i.asking.lon, kind: "hospital", label: i.asking.name, size: 36, top: true,
      tone: i.status === "accepted" ? "var(--ok)" : "var(--warn)" });
    lines.push({ id: "route-" + i.id, points: i.route?.length ? i.route : [[i.lat, i.lon], [i.asking.lat, i.asking.lon]], dashed: !i.route?.length });
  }
  if (i.backup) pins.push({ id: "backup-" + i.id, lat: i.backup.lat, lon: i.backup.lon, kind: "hospital", label: "Backup: " + i.backup.name, soft: true, tone: "var(--warn)" });
  if (i.position) pins.push({ id: "car-" + i.id, lat: i.position.lat, lon: i.position.lon, kind: "vehicle", label: "Coming by own vehicle", glide: true, top: true });
  return { pins, lines };
}
