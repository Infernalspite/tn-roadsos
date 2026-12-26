import { Ambulance, ArrowRight, Bot, ChevronRight, ClipboardList, Cross, Flame, LocateFixed, Mic, Phone, Share2, Shield, Siren, Truck, WifiOff } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, Card, cx, SectionTitle, Skeleton } from "../../components/common/ui";
import { CallButtons, PlaceRow, SosButton } from "../../components/emergency/parts";
import { RoadMap, type Pin } from "../../components/maps/RoadMap";
import { ArrangeButton, ArrangeGrid, useArrange, type Tile } from "../../components/motion/Arrange";
import { Floating } from "../../components/motion/Floating";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { ago } from "../../utils/format";
import { dial, mapLink, nearest } from "../../utils/geo";

export default function CitizenHome() {
  const t = useT();
  useTitle(t("home"));
  const places = useReference(s => s.places), ready = useReference(s => s.ready);
  const spot = usePrefs(s => s.spot), reports = usePrefs(s => s.reports), lang = usePrefs(s => s.lang);
  const openSos = useUi(s => s.openSos), pickPlace = useUi(s => s.setPlacePicker);
  const go = useNavigate();
  const [shared, setShared] = useState(false);
  const mapBox = useRef<HTMLDivElement>(null);
  const tilesState = useArrange("home");

  const hospitals = spot ? nearest(places, spot, "hospital", 3) : [];
  const first = hospitals[0];
  const pins: Pin[] = spot ? [{ id: "me", ...spot, kind: "me", label: spot.name, size: 32, pulse: true },
    ...hospitals.map(h => ({ id: h.id, lat: h.lat, lon: h.lon, kind: "hospital" as const, label: h.name }))] : [];

  const share = async () => {
    if (!spot) return pickPlace(true);
    const text = t("sms_body", { link: mapLink(spot) });
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(mapLink(spot)); setShared(true); setTimeout(() => setShared(false), 2000); }
    } catch { /* the person closed the share sheet */ }
  };

  const tile = (id: string, icon: ReactNode, label: string, run: () => void, tone = "bg-hl text-accent"): Tile => ({
    id, node: (
      <button type="button" onClick={run} className="group flex h-full w-full flex-col items-center gap-2 rounded-[24px] border border-line bg-surface px-1.5 py-3.5 text-center shadow-soft transition-all hover:-translate-y-0.5 hover:border-accent active:scale-95">
        <span className={cx("grid size-12 place-items-center rounded-full transition-transform group-hover:scale-110", tone)}>{icon}</span>
        <span className="quick-label text-xs font-semibold leading-tight">{label}</span>
      </button>
    ),
  });
  const tiles: Tile[] = [
    tile("report", <Siren size={22} />, t("report"), () => go("/app/report"), "bg-danger/12 text-danger"),
    tile("share", <Share2 size={22} />, shared ? t("copied") : t("share_location"), () => void share()),
    tile("voice", <Mic size={22} />, t("voice_report"), () => go("/app/report?voice=1")),
    tile("hospital", <Cross size={22} />, t("find_hospital"), () => go("/app/nearby?kind=hospital")),
    tile("ambulance", <Ambulance size={22} />, t("find_ambulance"), () => go("/app/nearby?kind=ambulance")),
    tile("police", <Shield size={22} />, t("find_police"), () => go("/app/nearby?kind=police")),
    tile("fire", <Flame size={22} />, t("find_fire"), () => go("/app/nearby?kind=fire")),
    tile("repair", <Truck size={22} />, t("find_rescue"), () => go("/app/nearby?kind=repair")),
  ];

  const ideas = lang === "ta" ? ["அருகில் மருத்துவமனை", "பஞ்சர் கடை", "என் உரிமைகள்"] : ["Nearest hospital", "Puncture shop", "Is treatment free?"];

  return (
    <div className="grid gap-4 lg:grid-cols-12">
      <Card className="flex flex-col items-center justify-center overflow-hidden px-4 py-5 lg:col-span-5">
        <p className="text-center font-display text-lg font-extrabold">{t("tagline")}</p>
        <SosButton onPress={openSos} size={188} />
        <CallButtons className="w-full" />
      </Card>

      <div ref={mapBox} className="relative h-72 overflow-hidden rounded-[28px] border border-line shadow-soft lg:col-span-7 lg:h-auto lg:min-h-[24rem]">
        <div className="absolute inset-0"><RoadMap pins={pins} focus={spot} focusZoom={13} centre={spot ? [spot.lat, spot.lon] : undefined} zoom={spot ? 13 : 6.5} /></div>
        <Link to="/app/nearby" className="panel absolute right-3 top-3 z-[500] inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-[13px] font-bold shadow-float">{t("open_map")}<ArrowRight size={14} /></Link>
        {!spot && (
          <div className="absolute inset-0 z-[400] grid place-items-center bg-bg/60 backdrop-blur-sm">
            <Button icon={<LocateFixed size={18} />} onClick={() => pickPlace(true)}>{t("set_location")}</Button>
          </div>
        )}
        {first && (
          <Floating frame={mapBox} delay={0.3} className="!absolute bottom-8 left-3 z-[600]">
            <div className="panel flex w-64 items-center gap-2.5 rounded-[22px] p-2.5 shadow-float">
              <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-raised text-accent"><Cross size={19} /></span>
              <span className="min-w-0 flex-1"><b className="block truncate text-sm">{(lang === "ta" && first.ta) || first.name || t("one_hospital")}</b><span className="block text-[11px] text-muted">{t("km", { n: first.km.toFixed(1) })} · {t("nearest_help")}</span></span>
              {first.phone && <a href={dial(first.phone)} draggable={false} aria-label={`${t("call")}: ${first.name}`} className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-accent-ink"><Phone size={16} /></a>}
            </div>
          </Floating>
        )}
      </div>

      <section className="lg:col-span-12">
        <SectionTitle title={t("quick")} action={<ArrangeButton state={tilesState} />} />
        <ArrangeGrid tiles={tiles} state={tilesState} className="quick-grid grid grid-cols-4 gap-2.5 lg:grid-cols-8" />
      </section>

      <section className="lg:col-span-7">
        <SectionTitle title={t("nearest_help")} sub={spot?.name && t("near", { name: spot.name })}
          action={<Link to="/app/nearby" className="text-sm font-semibold text-accent">{t("see_all")}</Link>} />
        {!ready ? <div className="space-y-2"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>
          : !spot ? <Card className="p-5 text-sm text-muted">{t("pick_hint")}</Card>
            : <ul className="space-y-2.5">{hospitals.map(h => <PlaceRow key={h.id} place={h} />)}</ul>}
      </section>

      <div className="space-y-4 lg:col-span-5">
        {reports.length > 0 && (
          <section>
            <SectionTitle title={t("your_reports")} action={<Link to="/app/reports" className="text-sm font-semibold text-accent">{t("see_all")}</Link>} />
            <div className="space-y-2">
              {reports.slice(0, 2).map(r => (
                <Link key={r.token} to={"/app/reports/" + r.id} className="flex items-center gap-3 rounded-[24px] border border-line bg-surface p-4 shadow-soft hover:border-accent">
                  <ClipboardList size={19} className="text-accent" />
                  <span className="min-w-0"><span className="block truncate font-semibold">{r.id} · {r.place}</span><span className="text-xs text-muted">{ago(r.t)}</span></span>
                  <ChevronRight size={18} className="ml-auto text-muted" />
                </Link>
              ))}
            </div>
          </section>
        )}

        <section className="panel rounded-[28px] p-5">
          <Link to="/app/assistant" className="flex items-center gap-3">
            <span className="grid size-11 shrink-0 place-items-center rounded-full bg-raised text-accent"><Bot size={22} /></span>
            <span><span className="block font-display font-bold">{t("ask_title")}</span><span className="block text-[12px] text-muted">{t("ask_sub")}</span></span>
            <ArrowRight size={18} className="ml-auto shrink-0" />
          </Link>
          <p className="mt-4 text-[11px] text-muted">{t("example")}</p>
          <p className="ml-auto mt-1 w-fit max-w-[88%] rounded-[20px] rounded-tr-md bg-accent px-4 py-2.5 text-[13px] text-accent-ink">{t("example_q")}</p>
          <p className="mt-2 w-fit max-w-[88%] rounded-[20px] rounded-tl-md bg-raised px-4 py-2.5 text-[13px]">{t("example_a")}</p>
          <p className="mt-4 text-[11px] text-muted">{t("try_asking")}</p>
          <div className="mt-1.5 flex flex-wrap gap-2">
            {ideas.map(q => <Link key={q} to={"/app/assistant?q=" + encodeURIComponent(q)} className="rounded-full border border-line px-3.5 py-1.5 text-[13px] font-semibold hover:bg-raised">{q}</Link>)}
          </div>
        </section>

        <Card className="flex gap-3 p-4">
          <WifiOff size={20} className="shrink-0 text-muted" />
          <p className="text-[13px] text-muted"><b className="block text-ink">{t("offline_title")}</b>{t("offline_body")}</p>
        </Card>
      </div>
    </div>
  );
}
