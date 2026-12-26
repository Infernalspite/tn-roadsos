import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Card, Empty, Input, Segmented, Skeleton } from "../../components/common/ui";
import { PlaceRow } from "../../components/emergency/parts";
import { KIND, type PinKind } from "../../components/maps/icons";
import { RoadMap, type Pin } from "../../components/maps/RoadMap";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import type { PlaceKind } from "../../services/types";
import { nearest } from "../../utils/geo";

const KINDS: [PlaceKind, string][] = [["hospital", "find_hospital"], ["ambulance", "find_ambulance"], ["police", "find_police"],
  ["fire", "find_fire"], ["repair", "find_rescue"], ["puncture", "find_puncture"], ["showroom", "find_showroom"]];

export default function Nearby() {
  const t = useT();
  useTitle(t("nearby"));
  const places = useReference(s => s.places), ready = useReference(s => s.ready);
  const spot = usePrefs(s => s.spot), lang = usePrefs(s => s.lang);
  const pickPlace = useUi(s => s.setPlacePicker);
  const [params, setParams] = useSearchParams();
  const kind = (params.get("kind") as PlaceKind) || "hospital";
  const [picked, setPicked] = useState<string | null>(null);
  const [text, setText] = useState("");

  const list = useMemo(() => {
    if (!spot) return [];
    const q = text.trim().toLowerCase();
    const pool = q ? places.filter(p => (p.name + " " + p.ta).toLowerCase().includes(q)) : places;
    return nearest(pool, spot, kind, 20);
  }, [places, spot, kind, text]);

  const chosen = list.find(p => p.id === picked);
  // Frame the person and the closest few, so the pins do not sit on top of each other.
  const around = spot && list.length > 0 ? [spot, ...list.slice(0, 8)].map(p => [p.lat, p.lon] as [number, number]) : undefined;
  const pins: Pin[] = [
    ...(spot ? [{ id: "me", lat: spot.lat, lon: spot.lon, kind: "me" as const, label: spot.name || t("your_location"), size: 32, pulse: true }] : []),
    ...list.map(p => ({ id: p.id, lat: p.lat, lon: p.lon, kind: kind as PinKind, label: (lang === "ta" && p.ta) || p.name || t("one_" + p.kind),
      picked: p.id === picked, soft: p.id !== picked, onClick: () => { setPicked(p.id); document.getElementById("place-" + p.id)?.scrollIntoView({ behavior: "smooth", block: "nearest" }); } })),
  ];

  return (
    <div className="space-y-4">
      <h1 className="sr-only">{t("nearby")}</h1>
      <Segmented id="kinds" label={t("nearby")} value={kind} onChange={k => { setPicked(null); setParams({ kind: k }, { replace: true }); }}
        options={KINDS.map(([k, label]) => { const Icon = KIND[k as PinKind].icon; return [k, <><Icon size={15} />{t(label)}</>]; })} className="w-full" />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <div className="h-72 overflow-hidden rounded-[20px] border border-line lg:sticky lg:top-20 lg:h-[calc(100dvh-10rem)]">
          <RoadMap pins={pins} focus={chosen ?? spot} fit={chosen ? undefined : around} focusZoom={chosen ? 15 : 13} centre={spot ? [spot.lat, spot.lon] : undefined} zoom={spot ? 12 : 6.5} />
        </div>
        <div className="space-y-3">
          <div className="relative">
            <Search size={17} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
            <Input value={text} onChange={e => setText(e.target.value)} placeholder={t("search")} aria-label={t("search")} className="!pl-11" />
          </div>
          {!ready ? <><Skeleton className="h-28" /><Skeleton className="h-28" /></>
            : !spot ? <Card><Empty icon={<Search size={22} />} title={t("pick_hint")}><button type="button" className="font-semibold text-accent" onClick={() => pickPlace(true)}>{t("set_location")}</button></Empty></Card>
              : list.length === 0 ? <Card><Empty icon={<Search size={22} />} title="Nothing on the map matches" /></Card>
                : <ul className="space-y-2.5">{list.map(p => <div key={p.id} id={"place-" + p.id}><PlaceRow place={p} picked={p.id === picked} onPick={() => setPicked(p.id)} /></div>)}</ul>}
          <p className="text-xs text-muted">{t("unchecked")} {t("distances")}</p>
        </div>
      </div>
    </div>
  );
}
