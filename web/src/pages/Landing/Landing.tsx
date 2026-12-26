/* The public front door. SOS first; everything else explains itself underneath. */
import { motion } from "framer-motion";
import { ArrowRight, Building2, Cross, Flame, LocateFixed, Phone, Radio, Shield, Siren, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { LangToggle, Logo, ThemeToggle } from "../../components/common/controls";
import { NetworkBackground } from "../../components/common/NetworkBackground";
import { Button, buttonClass, Card, cx, DemoTag, Item, Stagger } from "../../components/common/ui";
import { SosButton } from "../../components/emergency/parts";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useCountUp, useLocate, usePoll, useT, useTitle } from "../../hooks";
import { publicApi } from "../../services/api";
import { dial, directions, nearest } from "../../utils/geo";

function Figure({ value, label, tone }: { value: number | undefined; label: string; tone?: string }) {
  const counted = useCountUp(value ?? 0);
  return (
    <div className="px-1">
      <p className={cx("font-display text-3xl font-extrabold tabular-nums sm:text-4xl", tone)}>{value === undefined ? "–" : counted.toLocaleString("en-IN")}</p>
      <p className="mt-1 text-[13px] text-muted">{label}</p>
    </div>
  );
}

function NearbyStrip() {
  const t = useT();
  const places = useReference(s => s.places);
  const spot = usePrefs(s => s.spot), lang = usePrefs(s => s.lang);
  const pickPlace = useUi(s => s.setPlacePicker);
  const { locate, state } = useLocate();
  const kinds = [["hospital", Cross, "text-accent bg-accent/10"], ["police", Shield, "text-[#6d55d9] bg-[#6d55d9]/12"], ["fire", Flame, "text-warn bg-warn/12"]] as const;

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
    <Stagger key={spot.lat + "," + spot.lon} className="grid gap-3 md:grid-cols-3">
      {kinds.map(([kind, Icon, tone]) => {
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
  const steps = [1, 2, 3, 4];

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-[1000] border-b border-line/70 bg-bg/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4">
          <Logo compact />
          <div className="ml-auto flex items-center gap-2">
            <LangToggle /><ThemeToggle />
            <Link to="/login" className={buttonClass("dark", "md")}>{t("sign_in")}</Link>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden">
        <NetworkBackground className="absolute right-[-6%] top-2 h-[96%] opacity-40 max-lg:right-[-30%] max-lg:opacity-20" />
        <div className="drift pointer-events-none absolute -left-40 top-0 size-[30rem] rounded-full bg-accent/10 blur-3xl" aria-hidden />
        <div className="relative mx-auto grid max-w-6xl items-center gap-8 px-4 pb-12 pt-10 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:pb-20 lg:pt-16">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }} className="max-lg:text-center">
            <h1 className="font-display text-[clamp(2rem,4.3vw,3.25rem)] font-extrabold leading-[1.1] tracking-tight [text-wrap:balance] [&>span]:[text-wrap:balance]">
              <span className="block">{t("hero_1")}</span>
              <span className="block">{t("hero_2")}</span>
            </h1>
            <p className="mt-5 max-w-xl text-lg text-muted max-lg:mx-auto">{t("hero_sub")}</p>
            <div className="mt-7 flex flex-wrap gap-3 max-lg:justify-center">
              <Link to="/app" className={buttonClass("primary", "lg")}>{t("open_app")}<ArrowRight size={19} /></Link>
              <a href="tel:108" className={buttonClass("outline-danger", "lg")}><Phone size={18} />{t("call_108")}</a>
              <a href="tel:112" className={buttonClass("outline-danger", "lg")}><Phone size={18} />{t("call_112")}</a>
            </div>
          </motion.div>
          <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.15, duration: 0.5 }} className="flex justify-center max-lg:order-first">
            <SosButton onPress={openSos} size={224} />
          </motion.div>
        </div>
      </section>

      <div className="mx-auto max-w-6xl space-y-14 px-4 pb-16">
        <section>
          <h2 className="mb-3 text-xl font-bold">{t("nearest_help")}{spot?.name && <span className="font-medium text-muted"> · {t("near", { name: spot.name })}</span>}</h2>
          <NearbyStrip />
        </section>

        <section>
          <h2 className="mb-6 text-2xl font-extrabold sm:text-3xl">{t("how_title")}</h2>
          <ol className="relative grid gap-6 md:grid-cols-4">
            <span aria-hidden className="absolute left-6 top-6 hidden h-px w-[calc(75%+2rem)] bg-line md:block" />
            {steps.map(n => (
              <motion.li key={n} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ delay: n * 0.08 }}
                className="relative flex gap-4 md:block">
                <span className={cx("relative grid size-12 shrink-0 place-items-center rounded-full border-4 border-bg font-display text-lg font-extrabold", n === 1 ? "bg-danger text-white" : "bg-ink text-bg")}>{n}</span>
                <div className="md:mt-3">
                  <h3 className="font-bold">{t("how_" + n)}</h3>
                  <p className="mt-1 text-sm text-muted">{t("how_" + n + "b")}</p>
                </div>
              </motion.li>
            ))}
          </ol>
        </section>

        <section className="rounded-[28px] border border-line bg-surface p-6 shadow-soft sm:p-8">
          <div className="mb-6 flex flex-wrap items-center gap-3">
            <h2 className="text-xl font-bold">{t("live_title")}</h2>
            <DemoTag>{t("simulated")}</DemoTag>
          </div>
          <div className="grid grid-cols-2 gap-6 sm:grid-cols-3 lg:grid-cols-5">
            <Figure value={live?.active} label={t("live_active")} tone={live?.active ? "text-danger" : ""} />
            <Figure value={live?.accepted} label={t("live_accepted")} />
            <Figure value={count("hospital")} label={t("live_hospitals")} />
            <Figure value={count("police")} label={t("live_police")} />
            <Figure value={places.length ? Object.keys(checked).length : undefined} label={t("live_checked")} />
          </div>
          <p className="mt-6 text-[13px] text-muted">{t("live_note")}</p>
        </section>

        <section>
          <h2 className="mb-4 text-xl font-bold">{t("who_are_you")}</h2>
          <div className="grid gap-4 md:grid-cols-3">
            {([["/app", UserRound, "role_citizen"], ["/login?role=control", Radio, "role_control"], ["/login?role=hospital", Building2, "role_hospital"]] as const).map(([to, Icon, key]) => (
              <Link key={key} to={to} className="group rounded-[24px] border border-line bg-surface p-6 transition-all hover:-translate-y-1 hover:border-accent hover:shadow-float">
                <span className="grid size-12 place-items-center rounded-2xl bg-accent/10 text-accent"><Icon size={23} /></span>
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
