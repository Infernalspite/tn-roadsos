import { Ambulance, ArrowRight, Bot, ChevronRight, ClipboardList, Flame, LocateFixed, Mic, Shield, Share2, Siren, Cross, Truck, WifiOff } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, buttonClass, Card, Item, SectionTitle, Skeleton, Stagger, cx } from "../../components/common/ui";
import { CallButtons, PlaceRow, SosButton } from "../../components/emergency/parts";
import { RoadMap, type Pin } from "../../components/maps/RoadMap";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { ago } from "../../utils/format";
import { mapLink, nearest } from "../../utils/geo";

export default function CitizenHome() {
  const t = useT();
  useTitle(t("home"));
  const places = useReference(s => s.places), ready = useReference(s => s.ready);
  const spot = usePrefs(s => s.spot), reports = usePrefs(s => s.reports);
  const openSos = useUi(s => s.openSos), pickPlace = useUi(s => s.setPlacePicker);
  const go = useNavigate();
  const [shared, setShared] = useState(false);

  const hospitals = spot ? nearest(places, spot, "hospital", 3) : [];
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

  const actions: [ReactNode, string, () => void, string?][] = [
    [<Siren size={22} />, t("report"), () => go("/app/report"), "text-danger bg-danger/10"],
    [<Share2 size={22} />, shared ? t("copied") : t("share_location"), () => void share()],
    [<Mic size={22} />, t("voice_report"), () => go("/app/report?voice=1")],
    [<Cross size={22} />, t("find_hospital"), () => go("/app/nearby?kind=hospital")],
    [<Ambulance size={22} />, t("find_ambulance"), () => go("/app/nearby?kind=ambulance")],
    [<Shield size={22} />, t("find_police"), () => go("/app/nearby?kind=police")],
    [<Flame size={22} />, t("find_fire"), () => go("/app/nearby?kind=fire")],
    [<Truck size={22} />, t("find_rescue"), () => go("/app/nearby?kind=repair")],
  ];

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="space-y-6">
        <Card className="relative flex flex-col items-center overflow-hidden px-4 py-5">
          <div className="drift pointer-events-none absolute -top-24 size-72 rounded-full bg-danger/10 blur-3xl" aria-hidden />
          <p className="relative text-center font-display text-lg font-extrabold">{t("tagline")}</p>
          <SosButton onPress={openSos} size={188} />
          <CallButtons className="relative w-full" />
        </Card>

        <section>
          <SectionTitle title={t("quick")} />
          <Stagger className="quick-grid grid grid-cols-4 gap-2.5">
            {actions.map(([icon, label, run, tone]) => (
              <Item key={label}>
                <button type="button" onClick={run} className="group flex h-full w-full flex-col items-center gap-2 rounded-[20px] border border-line bg-surface px-1.5 py-3.5 text-center transition-all hover:-translate-y-0.5 hover:border-accent hover:shadow-soft active:scale-95">
                  <span className={cx("grid size-11 place-items-center rounded-2xl", tone ?? "bg-accent/10 text-accent")}>{icon}</span>
                  <span className="quick-label text-xs font-semibold leading-tight">{label}</span>
                </button>
              </Item>
            ))}
          </Stagger>
        </section>

        {reports.length > 0 && (
          <section>
            <SectionTitle title={t("your_reports")} action={<Link to="/app/reports" className="text-sm font-semibold text-accent">{t("see_all")}</Link>} />
            <div className="space-y-2">
              {reports.slice(0, 2).map(r => (
                <Link key={r.token} to={"/app/reports/" + r.id} className="flex items-center gap-3 rounded-2xl border border-line bg-surface p-4 hover:border-accent">
                  <ClipboardList size={19} className="text-accent" />
                  <span className="min-w-0"><span className="block truncate font-semibold">{r.id} · {r.place}</span><span className="text-xs text-muted">{ago(r.t)}</span></span>
                  <ChevronRight size={18} className="ml-auto text-muted" />
                </Link>
              ))}
            </div>
          </section>
        )}
      </div>

      <div className="space-y-6">
        <section>
          <SectionTitle title={t("map_preview")} sub={spot?.name && t("near", { name: spot.name })}
            action={<Link to="/app/nearby" className="text-sm font-semibold text-accent">{t("open_map")}</Link>} />
          <div className="relative h-60 overflow-hidden rounded-[20px] border border-line">
            <RoadMap pins={pins} focus={spot} focusZoom={13} centre={spot ? [spot.lat, spot.lon] : undefined} zoom={spot ? 13 : 6.5} />
            {!spot && (
              <div className="absolute inset-0 z-[500] grid place-items-center bg-bg/60 backdrop-blur-sm">
                <Button icon={<LocateFixed size={18} />} onClick={() => pickPlace(true)}>{t("set_location")}</Button>
              </div>
            )}
          </div>
        </section>

        <section>
          <SectionTitle title={t("nearest_help")} action={<Link to="/app/nearby" className="text-sm font-semibold text-accent">{t("see_all")}</Link>} />
          {!ready ? <div className="space-y-2"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>
            : !spot ? <Card className="p-5 text-sm text-muted">{t("pick_hint")}</Card>
              : <ul className="space-y-2.5">{hospitals.map(h => <PlaceRow key={h.id} place={h} />)}</ul>}
        </section>

        <Link to="/app/assistant" className="flex items-center gap-4 rounded-[20px] bg-gradient-to-br from-accent to-[#0a2f9e] p-5 text-white shadow-soft transition-transform hover:-translate-y-0.5">
          <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-white/15"><Bot size={24} /></span>
          <span><span className="block font-display font-bold">{t("ask_title")}</span><span className="block text-[13px] text-white/80">{t("ask_sub")}</span></span>
          <ArrowRight size={20} className="ml-auto shrink-0" />
        </Link>

        <Card className="flex gap-3 p-4">
          <WifiOff size={20} className="shrink-0 text-muted" />
          <p className="text-[13px] text-muted"><b className="block text-ink">{t("offline_title")}</b>{t("offline_body")}</p>
        </Card>
      </div>
    </div>
  );
}
