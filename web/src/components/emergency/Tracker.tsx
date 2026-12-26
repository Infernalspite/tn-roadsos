/* Follow one report: where to go, the ambulance, the hospital's answer, and what the person at the scene can do. */
import { AnimatePresence, motion } from "framer-motion";
import { Ambulance, Camera, Car, Check, ChevronDown, HeartPulse, Mic, Navigation, Phone, ShieldAlert, Users, Video } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { usePrefs, type OwnReport } from "../../context/store";
import { useOnline, usePoll, useT } from "../../hooks";
import { sceneApi } from "../../services/api";
import type { PublicIncident } from "../../services/types";
import { clock, OPEN, whole } from "../../utils/format";
import { dial, directions, inState, mapLink, sms } from "../../utils/geo";
import { Badge, Button, buttonClass, Card, cx, Input, Skeleton } from "../common/ui";
import { RoadMap, type Line, type Pin } from "../maps/RoadMap";
import { CallButtons, CapLines } from "./parts";

const KEYS = ["breathing", "head", "bone"] as const;
const nextQuestion = (a: Record<string, string>) => (Object.values(a).includes("yes") ? undefined : KEYS.find(k => !a[k]));
const WHY = ["emergency", "ct", "neuro", "ortho"];
const VEHICLES = ["auto", "car", "bike", "other"];

function Fold({ icon, title, children, open: initial = false }: { icon: ReactNode; title: string; children: ReactNode; open?: boolean }) {
  const [open, setOpen] = useState(initial);
  return (
    <div className="overflow-hidden rounded-2xl border border-line bg-surface">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex min-h-14 w-full items-center gap-3 px-4 text-left font-semibold">
        <span className="text-accent">{icon}</span>{title}
        <ChevronDown size={18} className={cx("ml-auto text-muted transition-transform", open && "rotate-180")} />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.25 }}>
            <div className="border-t border-line p-4">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function Tracker({ report }: { report: OwnReport }) {
  const t = useT();
  const ref = { id: report.id, token: report.token };
  const { data: view, error, setData } = usePoll(() => sceneApi.mine(ref), 3000, report.token);
  const [problem, setProblem] = useState("");
  const online = useOnline();

  // The last answer is kept on the phone, so the hospital and backup stay visible with no signal.
  const [kept] = useState<PublicIncident | null>(() => {
    try { return JSON.parse(localStorage.getItem("rs.view." + report.token) ?? "null"); } catch { return null; }
  });
  useEffect(() => { if (view) try { localStorage.setItem("rs.view." + report.token, JSON.stringify(view)); } catch { /* blocked */ } }, [view, report.token]);
  const shown = view ?? kept;

  const act = async (call: () => Promise<PublicIncident>) => {
    setProblem("");
    try { setData(await call()); return true; }
    catch (e) { setProblem((e as Error).message); return false; }
  };

  if (!shown) {
    if (error?.status === 403 || error?.status === 400)
      return <Card className="p-6 text-center text-muted">This report is no longer on the server. <br />{t("closed")}</Card>;
    return <div className="space-y-3"><Skeleton className="h-36" /><Skeleton className="h-24" /><Skeleton className="h-24" />{error && <CallButtons />}</div>;
  }
  return <View view={shown} token={report.token} act={act} problem={problem} offline={!online || !!error} />;
}

function View({ view, token, act, problem, offline }:
  { view: PublicIncident; token: string; act: (c: () => Promise<PublicIncident>) => Promise<boolean>; problem: string; offline: boolean }) {
  const t = useT();
  const ref = { id: view.id, token };
  const live = OPEN.includes(view.status);
  const door = view.asking && !["no_hospital", "rejected"].includes(view.status) ? view.asking : null;
  const unit = view.ambulance;

  const pins: Pin[] = [{ id: "crash", lat: view.lat, lon: view.lon, kind: "accident", label: view.place, pulse: live, size: 34 }];
  const lines: Line[] = [];
  if (door) {
    pins.push({ id: "door", lat: door.lat, lon: door.lon, kind: "hospital", label: door.name, size: 34 });
    lines.push({ id: "way", points: [[view.lat, view.lon], [door.lat, door.lon]], dashed: true });
  }
  if (unit && live && unit.stage !== "stood_down") pins.push({ id: "unit", lat: unit.lat, lon: unit.lon, kind: "ambulance", label: unit.name, glide: true, top: true });

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="space-y-4">
        <CallButtons />
        {offline && <p className="rounded-2xl bg-warn/10 px-4 py-2.5 text-sm font-medium text-warn">{t("offline_banner")}</p>}
        {problem && <p role="alert" className="rounded-2xl bg-danger/10 px-4 py-2.5 text-sm font-medium text-danger">{problem}</p>}
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-extrabold">{view.place}</h1>
          <Badge tone="muted">{view.id}</Badge>
          {view.priority === "high" && <Badge tone="danger">High priority</Badge>}
        </div>
        {view.status === "alert" && <p>{t("checking")}</p>}
        {view.status === "rejected" && <p>{t("closed")}</p>}
        {view.status === "arrived" && <p className="rounded-2xl bg-ok/10 px-4 py-3 font-semibold text-ok">{t("arrived")}</p>}
        {view.status === "no_hospital" && <p className="rounded-2xl bg-danger/10 px-4 py-3 font-bold text-danger">{t("no_hospital")}</p>}

        {door && (
          <motion.div key={door.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            className="rounded-[24px] border border-accent/30 bg-surface p-5 shadow-float">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-accent">{t("hospital_go")}</span>
              {view.status === "accepted" ? <Badge tone="good"><Check size={13} />{t("step_accepted")}</Badge> : <Badge tone="warn" dot>{t("step_asked")}</Badge>}
            </div>
            <p className="mt-1.5 font-display text-2xl font-extrabold leading-tight">{door.name}</p>
            <p className="mt-1 text-muted">{t(door.source === "road" ? "road_minutes" : "about_minutes", { n: whole(door.minutes) })}</p>
            <CapLines id={door.id} />
            <div className="mt-4 flex flex-wrap gap-2.5">
              <a href={directions(door)} target="_blank" rel="noreferrer" className={buttonClass("primary", "lg")}><Navigation size={18} />{t("directions")}</a>
              {door.phone && <a href={dial(door.phone)} className={buttonClass("outline", "lg")}><Phone size={18} />{t("call")} {door.phone}</a>}
            </div>
            {view.category && <p className="mt-3 text-sm">{t("rule_" + view.category)}</p>}
            {view.then && <p className="mt-1 text-sm font-semibold">→ {view.then.name}</p>}
            {!door.checked && <p className="mt-2 text-[13px] text-muted">{t("unchecked")}</p>}
          </motion.div>
        )}

        {door && view.backup && (
          <div className="flex items-center gap-3 rounded-2xl border border-dashed border-warn/60 bg-warn/8 p-4">
            <ShieldAlert size={22} className="shrink-0 text-warn" />
            <div className="min-w-0">
              <p className="text-[13px] font-semibold text-warn">{t("backup_door")}</p>
              <p className="font-semibold">{view.backup.name} <span className="font-normal text-muted">· {t("about_minutes", { n: whole(view.backup.minutes) })}</span></p>
            </div>
            <a href={directions(view.backup)} target="_blank" rel="noreferrer" aria-label={`${t("directions")}: ${view.backup.name}`}
              className="ml-auto grid size-11 shrink-0 place-items-center rounded-full bg-surface text-warn shadow-soft"><Navigation size={18} /></a>
          </div>
        )}

        {unit && live && (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-surface p-4">
            <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-[#e3760c]/12 text-[#e3760c]"><Ambulance size={22} /></span>
            <p className="font-semibold">{t("amb_" + unit.stage, { n: whole(unit.minutes_left) })}</p>
          </div>
        )}

        {["confirmed", "asking", "no_hospital"].includes(view.status) && <Triage view={view} onAnswer={a => act(() => sceneApi.answer(ref, a))} />}

        {view.turned_away.map(c => (
          <p key={c.name} className="rounded-2xl bg-raised px-4 py-2.5 text-sm"><b>{c.name}</b>: {t("claim_" + c.state)}</p>
        ))}
      </div>

      <div className="space-y-4">
        <div className="h-64 overflow-hidden rounded-[20px] border border-line lg:h-80">
          <RoadMap pins={pins} lines={lines} fit={door ? [[view.lat, view.lon], [door.lat, door.lon]] : undefined} focus={door ? null : view} zoom={12} centre={[view.lat, view.lon]} />
        </div>
        {live && <SceneActions view={view} ref_={ref} act={act} />}
        <Fold icon={<Check size={19} />} title={t("timeline")} open>
          <ol className="space-y-3">
            {view.steps.map((s, i) => (
              <motion.li key={i} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(i * 0.05, 0.4) }} className="relative flex gap-3 text-sm">
                <span className={cx("mt-1.5 size-2.5 shrink-0 rounded-full", i === view.steps.length - 1 ? "bg-accent ring-4 ring-accent/20" : "bg-muted/40")} />
                <span className="font-medium">{t("step_" + s.what)}</span>
                <time className="ml-auto tabular-nums text-muted">{clock(s.t)}</time>
              </motion.li>
            ))}
          </ol>
        </Fold>
      </div>
    </div>
  );
}

function Triage({ view, onAnswer }: { view: PublicIncident; onAnswer: (a: Record<string, string>) => Promise<boolean> }) {
  const t = useT();
  const [answers, setAnswers] = useState<Record<string, string> | null>(null);
  const [busy, setBusy] = useState(false);
  if (!answers) return (
    <Button block size="lg" variant={view.answers ? "outline" : "dark"} icon={<HeartPulse size={19} />} onClick={() => setAnswers({})}>
      {view.answers ? t("change_answers") : t("three_q")}
    </Button>
  );
  const key = nextQuestion(answers);
  const answer = async (value: string) => {
    const next = { ...answers, [key!]: value };
    setAnswers(next);
    if (!nextQuestion(next)) {
      setBusy(true);
      const ok = await onAnswer(next);
      setBusy(false);
      setAnswers(ok ? null : {});
    }
  };
  return (
    <Card className="p-5">
      <div className="mb-3 flex gap-1.5">{KEYS.map(k => <span key={k} className={cx("h-1.5 flex-1 rounded-full", answers[k] ? "bg-accent" : "bg-raised")} />)}</div>
      <AnimatePresence mode="wait">
        <motion.div key={key ?? "done"} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.18 }}>
          {key && <p className="mb-4 font-display text-xl font-extrabold leading-snug">{t("q_" + key)}</p>}
          <div className="grid gap-2.5">
            {key && ["yes", "no", "unsure"].map(v => (
              <Button key={v} block size="lg" variant={v === "yes" ? "danger" : "soft"} onClick={() => void answer(v)}>{t("answer_" + v)}</Button>
            ))}
          </div>
        </motion.div>
      </AnimatePresence>
      <Button block variant="ghost" loading={busy} className="mt-2" onClick={() => setAnswers(null)}>{t("back")}</Button>
    </Card>
  );
}

function SceneActions({ view, ref_, act }: { view: PublicIncident; ref_: { id: string; token: string }; act: (c: () => Promise<PublicIncident>) => Promise<boolean> }) {
  const t = useT();
  const family = usePrefs(s => s.family), set = usePrefs(s => s.set);
  const [turning, setTurning] = useState<string | null>(null);
  const [upload, setUpload] = useState<"" | "sending" | "sent" | "send_failed">("");
  const [sharing, setSharing] = useState(false);
  const watch = useRef<number | null>(null), last = useRef(0);
  const doors = [...new Map([view.asking, view.then, view.backup].filter(Boolean).map(d => [d!.id, d!])).values()];

  const stopShare = () => { if (watch.current !== null) navigator.geolocation.clearWatch(watch.current); watch.current = null; setSharing(false); };
  useEffect(() => stopShare, []);
  const share = () => {
    if (!navigator.geolocation || watch.current !== null) return;
    watch.current = navigator.geolocation.watchPosition(p => {
      if (Date.now() - last.current < 15000) return;
      const at = { lat: p.coords.latitude, lon: p.coords.longitude };
      if (!inState(at)) return;
      last.current = Date.now();
      setSharing(true);
      void act(() => sceneApi.position(ref_, at.lat, at.lon));
    }, stopShare, { enableHighAccuracy: true });
  };

  const send = async (file?: File) => {
    if (!file) return;
    setUpload("sending");
    try { await sceneApi.upload(ref_, file); setUpload("sent"); }
    catch { setUpload("send_failed"); }
  };

  const message = t("family_msg", { place: view.place, link: mapLink(view), hospital: view.asking?.name ?? "-" });
  return (
    <div className="space-y-2.5">
      <Fold icon={<Car size={19} />} title={t("own_vehicle")}>
        {view.coming ? (
          <div className="space-y-2">
            <p className="rounded-2xl bg-ok/10 px-4 py-3 text-sm font-semibold text-ok">{t("coming_told", { vehicle: t("v_" + view.coming.vehicle) })}</p>
            {sharing ? <><p className="text-sm text-muted">{t("sharing_position")}</p><Button variant="soft" onClick={stopShare}>{t("stop_sharing")}</Button></>
              : <Button variant="outline" onClick={share}>{t("share_location")}</Button>}
          </div>
        ) : (
          <>
            <p className="mb-3 text-sm text-muted">{t("own_hint")}</p>
            <div className="grid grid-cols-2 gap-2">
              {VEHICLES.map(v => <Button key={v} variant="soft" onClick={async () => { if (await act(() => sceneApi.coming(ref_, v))) share(); }}>{t("v_" + v)}</Button>)}
            </div>
          </>
        )}
      </Fold>

      {doors.length > 0 && (
        <Fold icon={<ShieldAlert size={19} />} title={t("sent_away")}>
          {!turning ? (
            <><p className="mb-2 text-sm text-muted">{t("turned_which")}</p>
              <div className="grid gap-2">{doors.map(d => <Button key={d.id} variant="outline" onClick={() => setTurning(d.id)}>{d.name}</Button>)}</div></>
          ) : (
            <><p className="mb-2 text-sm font-semibold">{doors.find(d => d.id === turning)?.name}: {t("turned_why")}</p>
              <div className="grid gap-2">
                {WHY.map(why => <Button key={why} variant="outline-danger" onClick={async () => { if (await act(() => sceneApi.turnedAway(ref_, turning, why))) setTurning(null); }}>{t("why_" + why)}</Button>)}
                <Button variant="ghost" onClick={() => setTurning(null)}>{t("back")}</Button>
              </div></>
          )}
        </Fold>
      )}

      <Fold icon={<Camera size={19} />} title={t("add_details")}>
        <p className="mb-2 text-sm font-semibold">{t("how_many")}</p>
        <div className="mb-4 flex gap-2">
          {[1, 2, 3, 4].map(n => <Button key={n} variant="soft" className="flex-1" onClick={() => void act(() => sceneApi.details(ref_, { injured: n }))}>{n === 4 ? "4+" : n}</Button>)}
        </div>
        <p className="mb-2 text-[13px] text-muted">{t("record_hint")}</p>
        <div className="grid grid-cols-3 gap-2">
          {([["photo", Camera, "image/jpeg,image/png,image/webp"], ["video", Video, "video/*"], ["voice_note", Mic, "audio/*"]] as const).map(([name, Icon, accept]) => (
            <label key={name} className={cx(buttonClass("outline", "md"), "!h-20 cursor-pointer flex-col !gap-1.5 !rounded-2xl focus-within:ring-4 focus-within:ring-accent/20")}>
              <Icon size={20} />{t(name)}
              <input type="file" accept={accept} capture={name === "voice_note" ? undefined : "environment"} className="sr-only"
                onChange={e => { void send(e.target.files?.[0]); e.target.value = ""; }} />
            </label>
          ))}
        </div>
        {upload && <p role="status" className={cx("mt-2 text-sm font-semibold", upload === "send_failed" ? "text-danger" : "text-ok")}>{t(upload)}</p>}
      </Fold>

      <Fold icon={<Users size={19} />} title={t("tell_family")}>
        <p className="mb-2 text-[13px] text-muted">{t("family_hint")}</p>
        <Input inputMode="tel" value={family} onChange={e => set({ family: e.target.value })} placeholder="98xxxxxxxx, 94xxxxxxxx" aria-label={t("family_numbers")} />
        <a href={sms(family, message)} className={cx(buttonClass("primary", "md", true), "mt-2.5")}>{t("family_send")}</a>
      </Fold>

      <Fold icon={<HeartPulse size={19} />} title={t("first_aid")}>
        <ul className="list-disc space-y-1.5 pl-5 text-sm">{["aid1", "aid2", "aid3", "aid4"].map(k => <li key={k}>{t(k)}</li>)}</ul>
        <p className="mt-3 text-[13px] text-muted">{t("aid_source")}</p>
      </Fold>
    </div>
  );
}
