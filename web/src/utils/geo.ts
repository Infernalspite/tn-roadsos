import type { Place, PlaceKind } from "../services/types";

type Point = { lat: number; lon: number };

export function km(a: Point, b: Point) {
  const rad = (d: number) => (d * Math.PI) / 180;
  const s = Math.sin(rad(b.lat - a.lat) / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(s));
}
/* The server's assumption too: road = 1.4 x straight line, at 25 km/h. An estimate, not traffic. */
export const driveMinutes = (distance: number) => Math.max(1, Math.round((distance * 1.4 * 60) / 25));
export const usable = (p: Place) => p.kind !== "hospital" || !["specialist", "closed", "small"].some(f => p.flags.includes(f));
export const nearest = (places: Place[], at: Point, kind: PlaceKind, count: number) =>
  places.filter(p => p.kind === kind && usable(p)).map(p => ({ ...p, km: km(at, p) }))
    .sort((a, b) => a.km - b.km).slice(0, count);
export const nearestTown = (towns: Place[], at: Point) => towns.reduce<Place | null>(
  (best, t) => (!best || km(at, t) < km(at, best) ? t : best), null);
export const inState = (p: Point) => p.lat >= 7.9 && p.lat <= 13.7 && p.lon >= 76.1 && p.lon <= 80.5;

export const directions = (p: Point) => `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}`;
export const mapLink = (p: Point) => `https://maps.google.com/?q=${p.lat.toFixed(5)},${p.lon.toFixed(5)}`;
export const dial = (phone: string) => "tel:" + phone.replace(/[^\d+]/g, "");
export const sms = (numbers: string, body: string) => `sms:${numbers.replace(/[^\d+,]/g, "")}?&body=${encodeURIComponent(body)}`;
export const TN_CENTRE: [number, number] = [10.85, 78.4];
