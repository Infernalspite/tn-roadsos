/* Where are you? GPS first; a town or a tap on the map when GPS is off. */
import { LocateFixed, MapPin, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useLocate, useT } from "../../hooks";
import { inState, nearestTown } from "../../utils/geo";
import { Modal } from "../common/Modal";
import { Button, Input } from "../common/ui";
import { RoadMap } from "../maps/RoadMap";

export function PlaceFields({ onDone }: { onDone?: () => void }) {
  const t = useT();
  const lang = usePrefs(s => s.lang), set = usePrefs(s => s.set), spot = usePrefs(s => s.spot);
  const towns = useReference(s => s.towns);
  const { locate, state } = useLocate();
  const [text, setText] = useState("");
  const [outside, setOutside] = useState(false);
  const found = useMemo(() => {
    const q = text.trim().toLowerCase();
    return q ? towns.filter(p => (p.name + " " + p.ta).toLowerCase().includes(q)).slice(0, 6) : [];
  }, [text, towns]);

  const choose = (lat: number, lon: number, name: string, source: "town" | "map") => {
    set({ spot: { lat, lon, name, source } });
    setText(""); onDone?.();
  };

  return (
    <div className="space-y-3">
      <Button block size="lg" loading={state === "busy"} icon={<LocateFixed size={19} />}
        onClick={async () => { if (await locate()) onDone?.(); }}>
        {state === "busy" ? t("locating") : t("use_gps")}
      </Button>
      {(state === "blocked" || state === "outside" || outside) && (
        <p role="alert" className="rounded-2xl bg-warn/10 px-4 py-2.5 text-sm font-medium text-warn">
          {state === "blocked" ? t("location_off") : t("outside_tn")}
        </p>
      )}
      <div className="relative">
        <Search size={17} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
        <Input value={text} onChange={e => setText(e.target.value)} placeholder={t("pick_town")} aria-label={t("pick_town")} className="!pl-11" />
      </div>
      {found.length > 0 && (
        <ul className="overflow-hidden rounded-2xl border border-line">
          {found.map(p => (
            <li key={p.id} className="border-b border-line last:border-0">
              <button type="button" className="flex w-full items-center gap-2.5 px-4 py-3 text-left hover:bg-raised"
                onClick={() => choose(p.lat, p.lon, (lang === "ta" && p.ta) || p.name, "town")}>
                <MapPin size={16} className="text-accent" />
                <span className="font-medium">{(lang === "ta" && p.ta) || p.name}</span>
                <span className="ml-auto text-xs text-muted">{p.district}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="h-56 overflow-hidden rounded-2xl border border-line">
        <RoadMap centre={spot ? [spot.lat, spot.lon] : undefined} zoom={spot ? 12 : 6.5}
          pins={spot ? [{ id: "me", ...spot, kind: "me", label: spot.name }] : []}
          onClick={(lat, lon) => {
            if (!inState({ lat, lon })) return setOutside(true);
            setOutside(false);
            const town = nearestTown(towns, { lat, lon });
            set({ spot: { lat, lon, name: town?.name ?? "", source: "map" } });
          }} />
      </div>
    </div>
  );
}

export function PlacePicker() {
  const open = useUi(s => s.place), setOpen = useUi(s => s.setPlacePicker);
  const spot = usePrefs(s => s.spot);
  const t = useT();
  return (
    <Modal open={open} onClose={() => setOpen(false)} title={t("choose_place")}>
      <PlaceFields onDone={() => setOpen(false)} />
      <Button block variant="dark" className="mt-3" disabled={!spot} onClick={() => setOpen(false)}>{t("done")}</Button>
    </Modal>
  );
}
