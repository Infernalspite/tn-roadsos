/* The public front door, as a board of rounded cards. SOS first; everything else explains itself underneath. */
import { motion } from "framer-motion";
import { ArrowRight, Bot, Building2, ClipboardPlus, Cross, Flame, LocateFixed, Phone, Radio, Shield, Siren, Truck, UserRound, Video } from "lucide-react";
import { useRef } from "react";
import { Link } from "react-router-dom";
import { DemoNotice } from "../../components/common/DemoNotice";
import { NetworkBackground } from "../../components/common/NetworkBackground";
import { Button, buttonClass, Card, cx, DemoTag, Item, Stagger } from "../../components/common/ui";
import { CallButtons, SosButton } from "../../components/emergency/parts";
import { RoadScene } from "../../components/landing/RoadScene";
import { Steps } from "../../components/landing/Steps";
import { Floating } from "../../components/motion/Floating";
import { PillNav, type Section } from "../../components/navigation/PillNav";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useCountUp, useLocate, usePoll, useT, useTitle } from "../../hooks";
import { publicApi } from "../../services/api";
import type { PlaceKind } from "../../services/types";
import { dial, directions, nearest } from "../../utils/geo";

const KINDS = [["hospital", Cross, "text-accent bg-accent/10"], ["police", Shield, "text-cyan bg-cyan/12"], ["fire", Flame, "text-warn bg-warn/12"]] as const;

function Figure({ value, label, tone }: { value: number | undefined; label: string; tone?: string }) {
  const counted = useCountUp(value ?? 0);
  return (
    <div className="rounded-[20px] bg-surface px-4 py-3">
      <p className={cx("font-display text-3xl font-extrabold tabular-nums", tone)}>{value === undefined ? "–" : counted.toLocaleString("en-IN")}</p>
      <p className="text-[12px] text-muted">{label}</p>
    </div>
  );
}

/* The cards that float over the drawing. Each shows something real: the nearest place, or the ambulance number. */
function Sticker({ kind }: { kind: PlaceKind | "call" }) {
  const t = useT();
  const places = useReference(s => s.places);
  const spot = usePrefs(s => s.spot), lang = usePrefs(s => s.lang);
  const pickPlace = useUi(s => s.setPlacePicker);
  const shell = "flex w-48 items-center gap-2.5 rounded-[20px] border border-line bg-surface p-2.5 text-ink shadow-float";

  if (kind === "call") return (
    <a href="tel:108" draggable={false} className={shell}>
      <span className="grid size-10 shrink-0 place-items-center rounded-2xl bg-danger text-white"><Phone size={18} /></span>
      <span className="min-w-0"><b className="block text-sm">{t("call_108")}</b><span className="block text-[11px] text-muted">{t("one_ambulance")}</span></span>
    </a>
  );

  const [, Icon, tone] = KINDS.find(k => k[0] === kind)!;
  const place = spot ? nearest(places, spot, kind, 1)[0] : undefined;
  const body = (
    <>
      <span className={cx("grid size-10 shrink-0 place-items-center rounded-2xl", tone)}><Icon size={18} /></span>
      <span className="min-w-0 text-left">
        <b className="block truncate text-sm">{place ? (lang === "ta" && place.ta) || place.name || t("one_" + kind) : t("find_" + kind)}</b>
        <span className="block truncate text-[11px] text-muted">{place ? t("km", { n: place.km.toFixed(1) }) : t("set_location")}</span>
      </span>
    </>
  );
  return place
    ? <Link to={"/app/nearby?kind=" + kind} draggable={false} className={shell}>{body}</Link>
    : <button type="button" onClick={() => pickPlace(true)} className={shell}>{body}</button>;
}

function NearbyStrip() {
  const t = useT();
  const places = useReference(s => s.places);
  const spot = usePrefs(s => s.spot), lang = usePrefs(s => s.lang);
  const pickPlace = useUi(s => s.setPlacePicker);
  const { locate, state } = useLocate();

  if (!spot) return (
    <Card className="flex flex-col items-start gap-3 p-5 sm:flex-row sm:items-center">
      <p className="text-muted">{t("pick_hint")}</p>
      <div className="flex flex-wrap gap-2 sm:ml-auto">
        <Button loading={state === "busy"} icon={<LocateFixed size={17} />} onClick={async () => { if (!(await locate())) pickPlace(true); }}>{t("use_gps")}</Button>
        <Button variant="outline" onClick={() => pickPlace(true)}>{t("town")}</Button>
      </div>
    </Card>
  );

  return (
    <Stagger key={spot.lat + "," + spot.lon} className="grid grid-cols-1 gap-3 md:grid-cols-3">
      {KINDS.map(([kind, Icon, tone]) => {
        const place = nearest(places, spot, kind, 1)[0];
        if (!place) return null;
        return (
          <Item key={kind}>
            <Card hover className="flex h-full items-center gap-3 p-4">
              <span className={cx("grid size-11 shrink-0 place-items-center rounded-2xl", tone)}><Icon size={21} /></span>
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold">{(lang === "ta" && place.ta) || place.name || t("one_" + kind)}</p>
                <p className="text-[13px] text-muted">{t("km", { n: place.km.toFixed(1) })}</p>
              </div>
              <a href={place.phone ? dial(place.phone) : directions(place)} {...(place.phone ? {} : { target: "_blank", rel: "noreferrer" })}
                aria-label={`${place.phone ? t("call") : t("directions")}: ${place.name}`}
                className="grid size-11 shrink-0 place-items-center rounded-full bg-raised hover:bg-line">
                {place.phone ? <Phone size={18} /> : <ArrowRight size={18} />}
              </a>
            </Card>
          </Item>
        );
      })}
    </Stagger>
  );
}

export default function Landing() {
  const t = useT();
  useTitle(t("tagline"));
  const openSos = useUi(s => s.openSos);
  const spot = usePrefs(s => s.spot);
  const places = useReference(s => s.places), checked = useReference(s => s.checked);
  const { data: live } = usePoll(publicApi.overview, 15000);
  const count = (kind: string) => (places.length ? places.filter(p => p.kind === kind).length : undefined);
  const hero = useRef<HTMLDivElement>(null);
  const sections: Section[] = [
    { to: "/app", label: t("open_app"), sub: t("nav_open_sub"), end: true },
    { to: "/app/nearby", label: t("nearby"), sub: t("nav_nearby_sub") },
    { to: "/app/reports", label: t("my_reports"), sub: t("nav_reports_sub") },
    { to: "/login", label: t("sign_in"), sub: t("nav_staff") },
  ];
  const bubbles = [["/app/report", ClipboardPlus, t("report"), "bg-danger text-white"], ["/app/nearby?kind=hospital", Cross, t("find_hospital"), "bg-accent text-accent-ink"],
    ["/app/assistant", Bot, t("assistant"), "bg-cyan text-white"], ["/app/nearby?kind=repair", Truck, t("find_rescue"), "bg-mint text-[#173b57]"]] as const;

  return (
    <div className="min-h-dvh">
      <PillNav sections={sections} />

      <div className="mx-auto max-w-6xl space-y-4 px-3 pb-12 pt-4">
        {/* the board: drawing, SOS, and what this is */}
        <motion.section initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="rounded-[36px] bg-hl p-3 dark:bg-surface sm:p-4">
          <div className="grid gap-3 lg:grid-cols-[minmax(0,7fr)_minmax(0,4fr)]">
            <div ref={hero} className="panel relative flex flex-col overflow-hidden rounded-[28px]">
              <NetworkBackground className="absolute right-[-8%] top-0 h-[70%] opacity-50 max-sm:opacity-25" />
              <div className="relative p-6 sm:p-8">
                <h1 className="hero-title max-w-md font-display text-[clamp(1.6rem,4vw,3rem)] font-extrabold leading-[1.1] tracking-tight [text-wrap:balance]">
                  <span className="block">{t("hero_1")}</span><span className="block">{t("hero_2")}</span>
                </h1>
                <p className="mt-4 max-w-md text-muted">{t("hero_sub")}</p>
                <div className="mt-5 flex flex-wrap gap-2.5">
                  <Link to="/app" className={buttonClass("primary", "md")}>{t("open_app")}<ArrowRight size={17} /></Link>
                  <Link to="/app/nearby?kind=hospital" className={buttonClass("outline", "md")}><Cross size={16} />{t("find_hospital")}</Link>
                </div>
              </div>
              <div className="relative mt-auto">
                <div className="relative z-10 flex flex-wrap items-center gap-3 px-5 pb-3 sm:px-8">
                  <Floating frame={hero} delay={0.3} tilt={-3}><Sticker kind="hospital" /></Floating>
                  <Floating frame={hero} delay={0.45} tilt={2}><Sticker kind="call" /></Floating>
                  <Floating frame={hero} delay={0.6} tilt={-1.5} className="max-sm:hidden"><Sticker kind="police" /></Floating>
                </div>
                <p className="px-6 text-[11px] text-muted sm:px-8">{t("drag_hint")} · {t("illustration")}</p>
                <RoadScene className="block h-36 w-full" />
              </div>
            </div>

            <div className="relative flex flex-col items-center justify-center rounded-[28px] bg-surface px-4 py-6 shadow-soft max-lg:order-first dark:bg-bg">
              <p className="text-center font-display text-lg font-extrabold">{t("sos_open")}</p>
              <SosButton onPress={openSos} size={204} />
              <CallButtons className="w-full max-w-xs" />
              <DemoNotice quiet className="mt-3 lg:absolute lg:inset-x-4 lg:bottom-3" />
            </div>
          </div>

          <div className="grid items-center gap-5 px-2 pb-2 pt-5 md:grid-cols-[auto_minmax(0,1fr)] md:gap-8">
            <ul className="flex justify-center gap-3 sm:gap-4">
              {bubbles.map(([to, Icon, label, tone], i) => (
                <motion.li key={to} initial={{ opacity: 0, scale: 0.4 }} animate={{ opacity: 1, scale: 1 }} transition={{ type: "spring", delay: 0.25 + i * 0.08 }}
                  whileHover={{ y: -6 }} whileTap={{ scale: 0.92 }}>
                  <Link to={to} className="flex w-[4.5rem] flex-col items-center gap-1.5 text-center sm:w-20">
                    <span className={cx("grid size-16 place-items-center rounded-full border-4 border-surface shadow-soft sm:size-[4.5rem]", tone)}><Icon size={24} /></span>
                    <span className="text-[11px] font-semibold leading-tight">{label}</span>
                  </Link>
                </motion.li>
              ))}
            </ul>
            <div className="max-md:text-center">
              <h2 className="text-xl font-extrabold text-accent">{t("about_title")}</h2>
              <p className="mt-1 text-sm">{t("about_body")}</p>
            </div>
          </div>
        </motion.section>

        <section>
          <h2 className="mb-2.5 px-2 pt-2 text-lg font-bold">{t("nearest_help")}{spot?.name && <span className="font-medium text-muted"> · {t("near", { name: spot.name })}</span>}</h2>
          <NearbyStrip />
        </section>

        <div className="grid gap-4 lg:grid-cols-2">
          <Steps />
          <section className="panel flex flex-col rounded-[28px] p-5 sm:p-7">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-extrabold">{t("live_title")}</h2>
              <DemoTag>{t("simulated")}</DemoTag>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2.5">
              <Figure value={live?.active} label={t("live_active")} tone={live?.active ? "text-danger" : ""} />
              <Figure value={live?.accepted} label={t("live_accepted")} />
              <Figure value={count("hospital")} label={t("live_hospitals")} />
              <Figure value={count("police")} label={t("live_police")} />
            </div>
            <p className="mt-3 text-[12px] text-muted">{t("live_checked")}: {places.length ? Object.keys(checked).length : "–"}. {t("live_note")}</p>
            <div className="mt-auto grid grid-cols-2 gap-2.5 pt-4">
              <Link to="/app" className={buttonClass("primary", "md", true)}>{t("open_app")}</Link>
              <Link to="/login" className={buttonClass("outline", "md", true)}>{t("sign_in")}</Link>
            </div>
          </section>
        </div>

        <section>
          <Link to="/app/cameras" className="group mb-4 flex items-center gap-4 rounded-[28px] border border-line bg-surface p-5 shadow-soft transition-all hover:-translate-y-1 hover:border-accent hover:shadow-float sm:p-6">
            <span className="grid size-12 shrink-0 place-items-center rounded-full bg-hl text-accent"><Video size={23} /></span>
            <span className="min-w-0 flex-1"><b className="block font-display text-lg">{t("cameras_title")}</b><span className="block text-sm text-muted">{t("cameras_teaser")}</span></span>
            <ArrowRight size={18} className="shrink-0 text-muted transition-transform group-hover:translate-x-1" />
          </Link>
          <h2 className="mb-2.5 px-2 pt-2 text-lg font-bold">{t("who_are_you")}</h2>
          <div className="grid gap-4 md:grid-cols-3">
            {([["/app", UserRound, "role_citizen"], ["/login?role=control", Radio, "role_control"], ["/login?role=hospital", Building2, "role_hospital"]] as const).map(([to, Icon, key]) => (
              <Link key={key} to={to} className="group rounded-[28px] border border-line bg-surface p-6 shadow-soft transition-all hover:-translate-y-1 hover:border-accent hover:shadow-float">
                <span className="grid size-12 place-items-center rounded-full bg-hl text-accent"><Icon size={23} /></span>
                <p className="mt-4 flex items-center gap-2 font-display text-lg font-bold">{t(key)}<ArrowRight size={18} className="text-muted transition-transform group-hover:translate-x-1" /></p>
                <p className="text-sm text-muted">{t(key + "_b")}</p>
              </Link>
            ))}
          </div>
        </section>
      </div>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-6 text-[13px] text-muted sm:flex-row sm:items-center">
          <p>{t("prototype")}. {t("unreviewed")}</p>
          <p className="sm:ml-auto">Map data © OpenStreetMap contributors (ODbL)</p>
          <button type="button" onClick={openSos} className="inline-flex items-center gap-1.5 font-bold text-danger"><Siren size={15} />{t("sos")}</button>
        </div>
      </footer>
    </div>
  );
}
