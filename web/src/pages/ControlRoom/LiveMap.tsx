/* The operations map: layers, legend, a detail drawer and logging a 112 call by pressing the spot. */
import { AnimatePresence, motion } from "framer-motion";
import { PhoneCall } from "lucide-react";
import type { LatLngBounds } from "leaflet";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Modal } from "../../components/common/Modal";
import { Button, cx, Input, Label } from "../../components/common/ui";
import { IncidentPanel } from "../../components/emergency/IncidentPanel";
import { KIND, type PinKind } from "../../components/maps/icons";
import { cameraPins, fleetPins, incidentExtras, incidentPins } from "../../components/maps/ops";
import { RoadMap, type Pin } from "../../components/maps/RoadMap";
import { useControl } from "../../context/control";
import { useReference } from "../../context/reference";
import { staffApi } from "../../services/api";

type Layer = "accident" | "ambulance" | "hospital" | "police" | "fire" | "camera";
const LAYERS: Layer[] = ["accident", "ambulance", "hospital", "police", "fire", "camera"];

export default function LiveMap() {
  const { state, run } = useControl();
  const places = useReference(s => s.places);
  const [params, setParams] = useSearchParams();
  const go = useNavigate();
  const picked = params.get("id");
  const select = (id: string | null) => setParams(id ? { id } : {}, { replace: true });
  const [on, setOn] = useState<Set<Layer>>(new Set(["accident", "ambulance", "camera"]));
  const [view, setView] = useState<{ zoom: number; bounds: LatLngBounds } | null>(null);
  const [calling, setCalling] = useState(false);
  const [spot, setSpot] = useState<{ lat: number; lon: number } | null>(null);
  const incident = state.incidents.find(i => i.id === picked);

  const extras = incidentExtras(incident);
  // Thousands of places would bury the map: show major ones far out, everything once zoomed in.
  const placePins = (kind: "hospital" | "police" | "fire"): Pin[] => {
    if (!view) return [];
    const close = view.zoom >= 10.5;
    return places.filter(p => p.kind === kind && view.bounds.contains([p.lat, p.lon]) && (close || kind !== "hospital" || p.flags.includes("major")))
      .slice(0, close ? 250 : 120)
      .map(p => ({ id: p.id, lat: p.lat, lon: p.lon, kind, label: p.name || KIND[kind].name, soft: true, size: close ? 26 : 18 }));
  };

  const pins: Pin[] = [
    ...(on.has("police") ? placePins("police") : []), ...(on.has("fire") ? placePins("fire") : []),
    ...(on.has("hospital") ? placePins("hospital") : []), ...(on.has("camera") ? cameraPins(state, () => go("/control/cctv")) : []),
    ...(on.has("ambulance") ? fleetPins(state, (view?.zoom ?? 7) < 10) : []),
    ...(on.has("accident") ? incidentPins(state.incidents, picked, select) : []), ...extras.pins,
    ...(spot ? [{ id: "call", ...spot, kind: "me" as const, label: "112 caller", tone: "var(--danger)", pulse: true, top: true }] : []),
  ];

  return (
    <div className="relative h-[calc(100dvh-9.5rem)] min-h-[30rem] overflow-hidden rounded-[28px] border border-line shadow-soft lg:h-[calc(100dvh-7rem)]">
      <RoadMap pins={pins} lines={extras.lines} focus={incident} focusZoom={12.5} onView={(zoom, bounds) => setView({ zoom, bounds })}
        onClick={calling ? (lat, lon) => setSpot({ lat, lon }) : undefined} className={cx(calling && "[&_.leaflet-container]:!cursor-crosshair")} />

      <div className="absolute left-3 top-3 z-[600] flex max-w-[calc(100%-1.5rem)] flex-wrap items-center gap-2">
        <Button variant={calling ? "danger" : "primary"} size="sm" icon={<PhoneCall size={15} />} aria-pressed={calling}
          onClick={() => { setCalling(!calling); setSpot(null); }}>{calling ? "Press the spot on the map" : "Log a 112 call"}</Button>
        {LAYERS.map(layer => {
          const meta = KIND[layer as PinKind], Icon = meta.icon, active = on.has(layer);
          return (
            <button key={layer} type="button" aria-pressed={active}
              onClick={() => { const next = new Set(on); if (active) next.delete(layer); else next.add(layer); setOn(next); }}
              className={cx("flex h-9 items-center gap-1.5 rounded-full border px-3 text-[13px] font-semibold shadow-soft transition-colors",
                active ? "border-accent bg-surface text-ink" : "border-line bg-surface/85 text-muted")}>
              <Icon size={15} style={{ color: active ? meta.tone : undefined }} />{meta.name}
            </button>
          );
        })}
      </div>

      <div className="absolute bottom-3 left-3 z-[600] hidden rounded-2xl border border-line bg-surface/95 px-3.5 py-2.5 text-xs shadow-soft sm:block">
        <p className="mb-1 font-bold">Accident marker</p>
        {[["var(--danger)", "High severity or needs a person"], ["var(--warn)", "In progress"], ["var(--ok)", "Hospital accepted"]].map(([colour, text]) => (
          <p key={text} className="flex items-center gap-2"><span className="size-2.5 rounded-full" style={{ background: colour }} />{text}</p>
        ))}
        <p className="mt-1 text-muted">Ambulances and their movement are simulated.</p>
      </div>

      <AnimatePresence>
        {incident && (
          <motion.aside key={incident.id} initial={{ x: "100%", opacity: 0.4 }} animate={{ x: 0, opacity: 1 }} exit={{ x: "100%", opacity: 0 }}
            transition={{ type: "spring", stiffness: 340, damping: 36 }}
            className="absolute bottom-0 right-0 z-[700] max-h-[65%] w-full overflow-y-auto border-line bg-surface shadow-float max-md:rounded-t-[24px] max-md:border-t md:top-0 md:max-h-none md:w-[25rem] md:border-l">
            <IncidentPanel incident={incident} onClose={() => select(null)} onSelect={select} />
          </motion.aside>
        )}
      </AnimatePresence>

      <CallModal spot={calling ? spot : null} onClose={() => setSpot(null)} onSend={async seen => {
        let id = "";
        const ok = await run(async () => { id = (await staffApi.report(spot!.lat, spot!.lon, { source: "112", ...seen })).incident.id; }, "112 call logged");
        if (ok) { setCalling(false); setSpot(null); select(id); }
      }} />
    </div>
  );
}

function CallModal({ spot, onClose, onSend }: { spot: { lat: number; lon: number } | null; onClose: () => void; onSend: (seen: { injured?: number; note?: string }) => Promise<void> }) {
  const [injured, setInjured] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal open={!!spot} onClose={onClose} title="Log a 112 call">
      <form className="space-y-3" onSubmit={async e => {
        e.preventDefault(); setBusy(true);
        await onSend({ ...(injured ? { injured: Math.min(99, Number(injured)) } : {}), ...(note.trim() ? { note: note.trim() } : {}) });
        setBusy(false); setInjured(""); setNote("");
      }}>
        <p className="text-[13px] tabular-nums text-muted">At {spot?.lat.toFixed(5)}, {spot?.lon.toFixed(5)}</p>
        <Label text="How many are hurt (if known)"><Input type="number" min={0} max={99} value={injured} onChange={e => setInjured(e.target.value)} /></Label>
        <Label text="What the caller said"><Input maxLength={300} value={note} onChange={e => setNote(e.target.value)} placeholder="No names or phone numbers" /></Label>
        <Button type="submit" block size="lg" loading={busy}>Raise the report</Button>
      </form>
    </Modal>
  );
}
