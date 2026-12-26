import L from "leaflet";
import { Ambulance, Camera, Car, Cross, Flame, Navigation, Shield, Siren, Store, Truck, Wrench, CircleDot } from "lucide-react";
import { GLYPH } from "./glyphs";
import type { Pin } from "./RoadMap";

export type PinKind = "accident" | "hospital" | "ambulance" | "police" | "fire" | "camera" | "repair" | "puncture" | "showroom" | "vehicle" | "me";

export const KIND: Record<PinKind, { icon: typeof Car; tone: string; name: string }> = {
  accident: { icon: Siren, tone: "var(--danger)", name: "Accident" },
  hospital: { icon: Cross, tone: "var(--accent)", name: "Hospital" },
  ambulance: { icon: Ambulance, tone: "#e3760c", name: "Ambulance" },
  police: { icon: Shield, tone: "#6d55d9", name: "Police" },
  fire: { icon: Flame, tone: "#c99a06", name: "Fire and rescue" },
  camera: { icon: Camera, tone: "#0d8f9e", name: "CCTV camera" },
  repair: { icon: Wrench, tone: "#7a6a53", name: "Vehicle rescue" },
  puncture: { icon: CircleDot, tone: "#7a6a53", name: "Puncture shop" },
  showroom: { icon: Store, tone: "#7a6a53", name: "Showroom" },
  vehicle: { icon: Truck, tone: "var(--cyan)", name: "Coming by own vehicle" },
  me: { icon: Navigation, tone: "var(--accent)", name: "You" },
};

const icons = new Map<string, L.DivIcon>();

/* Icons are cached so a poll does not rebuild every marker (which would restart its animations). */
export function pinIcon(pin: Pin) {
  const size = pin.size ?? 30, tone = pin.tone ?? KIND[pin.kind].tone;
  const key = [pin.kind, tone, size, pin.soft, pin.pulse, pin.picked, pin.glide].join("|");
  let icon = icons.get(key);
  if (!icon) {
    const px = Math.round(size * 0.55);
    const glyph = `<svg width="${px}" height="${px}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${GLYPH[pin.kind]}</svg>`;
    const classes = ["pin", pin.soft && "pin-soft", pin.pulse && "pin-pulse", pin.picked && "pin-picked"].filter(Boolean).join(" ");
    icon = L.divIcon({ html: `<div class="${classes}" style="--tone:${tone}">${glyph}</div>`, className: pin.glide ? "gliding" : "", iconSize: [size, size] });
    icons.set(key, icon);
  }
  return icon;
}
