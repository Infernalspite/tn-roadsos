/* The hospital desk: who is coming, how badly hurt, and one press to answer. */
import { AnimatePresence, motion } from "framer-motion";
import { Ambulance, Bell, Car, Check, Clock, Eye, History, MapPin, Phone, RotateCcw, ShieldCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Badge, Button, Card, cx, DemoTag, Empty } from "../../components/common/ui";
import { RoadMap, type Line, type Pin } from "../../components/maps/RoadMap";
import { staffApi } from "../../services/api";
import type { Desk, DeskRequest } from "../../services/types";
import { CATEGORY, clock, day, PRIORITY, STAGE, whole } from "../../utils/format";
import { km, mapLink } from "../../utils/geo";
import { CheckForm } from "../ControlRoom/Hospitals";

export interface DeskContext { desk: Desk; run: (action: () => Promise<unknown>, done?: string) => Promise<boolean> }
const useDesk = () => useOutletContext<DeskContext>();

export function Incoming() {
  const { desk } = useDesk();
  const hospital = desk.hospital;
  if (!hospital) return <Card><Empty icon={<Bell size={22} />} title="No hospital has a request yet">Requests appear here the moment a hospital is asked.</Empty></Card>;
  const waiting = desk.requests.filter(r => r.status === "asking").length;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h1 className="text-2xl font-extrabold">Incoming</h1>
        <p className="text-sm text-muted">{waiting ? `${waiting} waiting for your answer` : "Nothing waiting for an answer"}</p>
      </div>
      {!desk.requests.length && <Card><Empty icon={<Bell size={22} />} title="No patient on the way">Keep this screen open. A new request slides in here and can sound an alert.</Empty></Card>}
      <AnimatePresence initial={false}>
        {desk.requests.map(r => <Request key={r.id} request={r} />)}
      </AnimatePresence>
    </div>
  );
}

function Request({ request: r }: { request: DeskRequest }) {
  const { desk, run } = useDesk();
  const hospital = desk.hospital!;
  const [refusing, setRefusing] = useState(false);
  const [busy, setBusy] = useState("");
  const asking = r.status === "asking";
  const hurt = Math.max(0, ...r.reports.map(x => x.injured ?? 0));
  const notes = r.reports.map(x => [x.vehicles, x.note].filter(Boolean).join(": ")).filter(Boolean);
  const unit = r.ambulance;
  const act = async (name: string, action: () => Promise<unknown>, done: string) => { setBusy(name); await run(action, done); setBusy(""); };

  const pins: Pin[] = [
    { id: "h", lat: hospital.lat, lon: hospital.lon, kind: "hospital", label: hospital.name, size: 36, top: true },
    { id: "c", lat: r.lat, lon: r.lon, kind: "accident", label: r.place, pulse: asking },
  ];
  const lines: Line[] = [{ id: "l", points: [[r.lat, r.lon], [hospital.lat, hospital.lon]], dashed: true }];
  if (r.coming && r.position) pins.push({ id: "v", lat: r.position.lat, lon: r.position.lon, kind: "vehicle", label: "Coming by " + desk.vehicles[r.coming.vehicle], glide: true, top: true });
  else if (unit) pins.push({ id: "a", lat: unit.lat, lon: unit.lon, kind: "ambulance", label: unit.name + " (simulated)", glide: true });

  return (
    <motion.article layout initial={{ opacity: 0, y: -24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 60 }} transition={{ type: "spring", stiffness: 300, damping: 30 }}>
      <Card className={cx("overflow-hidden", asking && "border-warn/60 shadow-float")}>
        <div className={cx("flex flex-wrap items-center gap-3 px-5 py-3", r.priority === "high" ? "bg-danger/10" : "bg-raised")}>
          <h2 className="mr-auto font-display text-xl font-extrabold">{r.category ? CATEGORY[r.category] : "Road accident"}</h2>
          <Badge tone={r.priority === "high" ? "danger" : "warn"}>{PRIORITY[r.priority]} severity</Badge>
          <Badge tone={asking ? "warn" : "good"} dot={asking}>{asking ? "Awaiting your answer" : "You accepted"}</Badge>
          <span className="text-sm font-semibold text-muted">{r.id}</span>
        </div>
        <div className="grid gap-5 p-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
          <div className="space-y-4">
            <dl className="grid gap-4 sm:grid-cols-3">
              <div><dt className="flex items-center gap-1.5 text-[13px] text-muted"><Clock size={14} />Travel from scene</dt>
                <dd className="font-display text-3xl font-extrabold tabular-nums">{whole(r.minutes)}<span className="text-sm font-semibold text-muted"> min</span></dd></div>
              <div><dt className="flex items-center gap-1.5 text-[13px] text-muted"><MapPin size={14} />Accident</dt>
                <dd className="font-semibold leading-snug">{r.place}</dd>
                <a href={mapLink(r)} target="_blank" rel="noreferrer" className="text-[13px] font-semibold text-accent">{km(hospital, r).toFixed(1)} km away, open map</a></div>
              <div><dt className="text-[13px] text-muted">Reported injuries</dt>
                <dd className="font-semibold">{hurt ? `${hurt} hurt` : "Number not reported"}</dd>
                {r.detail.person_down && <dd className="text-[13px] text-danger">A person seen on the ground</dd>}</div>
            </dl>
            {notes.length > 0 && <ul className="list-disc pl-5 text-sm">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}

            <div className="flex items-start gap-3 rounded-2xl border border-line p-3.5 text-sm">
              <span className="text-[#e3760c]">{r.coming ? <Car size={21} /> : <Ambulance size={21} />}</span>
              {r.coming ? (
                <p><b>Arriving by {desk.vehicles[r.coming.vehicle]}, not by ambulance.</b><br /><span className="text-muted">
                  {r.position ? `${km(hospital, r.position).toFixed(1)} km from you, position sent at ${clock(r.position.t)}.` : "No live position shared yet."}</span></p>
              ) : unit ? (
                <p><b>{unit.name}</b> · {unit.kind}<br /><span className="text-muted">{STAGE[unit.stage]}{unit.minutes_left ? `, ${whole(unit.minutes_left)} min` : ""}</span> <DemoTag>Simulated</DemoTag></p>
              ) : <p className="text-muted">No ambulance is assigned to this case.</p>}
            </div>

            {!!r.media?.length && (
              <div className="grid gap-2 sm:grid-cols-2">
                {r.media.map(m => m.kind === "image" ? <img key={m.file} src={`/media/${r.id}/${m.file}`} alt="Photo from the scene" className="rounded-2xl" />
                  : m.kind === "video" ? <video key={m.file} src={`/media/${r.id}/${m.file}`} controls className="rounded-2xl" />
                    : <audio key={m.file} src={`/media/${r.id}/${m.file}`} controls className="w-full" />)}
              </div>
            )}

            {asking && (
              <AnimatePresence mode="wait" initial={false}>
                <motion.div key={refusing ? "why" : "ask"} initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.16 }}>
                  {!refusing ? (
                    <div className="space-y-2.5">
                      <div className="grid gap-2.5 sm:grid-cols-2">
                        <Button size="lg" loading={busy === "take"} icon={<Check size={20} />} className="!bg-ok !text-white"
                          onClick={() => void act("take", () => staffApi.reply(r.id, hospital.id, true), "Accepted: the control room has been told")}>We can take them</Button>
                        <Button size="lg" variant="outline-danger" icon={<X size={20} />} onClick={() => setRefusing(true)}>Cannot take</Button>
                      </div>
                      <Button block variant="ghost" disabled={r.seen} loading={busy === "seen"} icon={<Eye size={17} />}
                        onClick={() => void act("seen", () => staffApi.seen(r.id, hospital.id), "The control room can see you are looking")}>
                        {r.seen ? "Marked as seen" : "Acknowledge: we have seen it"}
                      </Button>
                    </div>
                  ) : (
                    <div>
                      <p className="mb-2 font-bold">Why not? One press sends them to the next hospital.</p>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {Object.entries(desk.reasons).map(([why, text]) => (
                          <Button key={why} size="lg" variant="outline-danger" loading={busy === why}
                            onClick={() => void act(why, () => staffApi.reply(r.id, hospital.id, false, why), "Passed to the next hospital")}>{text}</Button>
                        ))}
                      </div>
                      <Button variant="ghost" block className="mt-2" onClick={() => setRefusing(false)}>Back</Button>
                    </div>
                  )}
                </motion.div>
              </AnimatePresence>
            )}
            {!asking && <p className="rounded-2xl bg-ok/10 px-4 py-3 font-semibold text-ok">Get ready to receive. The case closes when the control room marks the arrival.</p>}
          </div>
          <div className="h-64 overflow-hidden rounded-2xl border border-line lg:h-full lg:min-h-64">
            <RoadMap pins={pins} lines={lines} fit={[[r.lat, r.lon], [hospital.lat, hospital.lon]]} centre={[hospital.lat, hospital.lon]} zoom={11} />
          </div>
        </div>
      </Card>
    </motion.article>
  );
}

export function Facility() {
  const { desk, run } = useDesk();
  const hospital = desk.hospital;
  const [saved, setSaved] = useState(false);
  const timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  if (!hospital) return <Card><Empty icon={<ShieldCheck size={22} />} title="Choose a hospital first" /></Card>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold">Facility</h1>
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <Card className="p-5">
          <h2 className="font-bold">What you can treat right now</h2>
          <p className="mb-4 text-[13px] text-muted">{desk.checked_on ? `Last check-in or phone check: ${desk.checked_on}.` : "Never checked."} This is a shift check-in, not a live bed count.</p>
          <CheckForm own key={hospital.id + desk.checked_on} hospital={hospital} last={{ caps: desk.caps }} onDone={async () => {
            await run(async () => {}, "Check-in saved");
            setSaved(true); timer.current = window.setTimeout(() => setSaved(false), 2500);
          }} />
          {saved && <p role="status" className="mt-2 text-center text-sm font-semibold text-ok">Saved</p>}
        </Card>
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="font-bold">Receiving status</h2>
            {desk.refused.length ? (
              <>
                <p className="mt-2"><Badge tone="danger">Marked unable</Badge> <span className="text-sm">{desk.refused.join(", ")}</span></p>
                <p className="mt-2 text-[13px] text-muted">Cases that need this are sent elsewhere until you restore.</p>
                <Button block className="mt-3" icon={<RotateCcw size={16} />} onClick={() => void run(() => staffApi.restore(hospital.id), "You are receiving again")}>We can receive again</Button>
              </>
            ) : <p className="mt-2"><Badge tone="good" dot>Receiving</Badge> <span className="text-sm text-muted">No refusal is in force.</span></p>}
          </Card>
          <Card className="p-5 text-sm">
            <h2 className="mb-1 font-bold">{hospital.name}</h2>
            <p className="flex items-center gap-2 text-muted"><Phone size={15} />{hospital.phone || "No number on the map"}</p>
            <p className="mt-1 flex items-center gap-2 text-muted"><MapPin size={15} /><a href={mapLink(hospital)} target="_blank" rel="noreferrer" className="text-accent">{hospital.lat.toFixed(4)}, {hospital.lon.toFixed(4)}</a></p>
          </Card>
        </div>
      </div>
    </div>
  );
}

const OUTCOME: Record<string, [string, "good" | "danger" | "warn"]> = {
  accepted: ["Accepted", "good"], arrived: ["Received", "good"], refused: ["Could not take", "danger"],
  turned_away: ["Turned away at the gate", "danger"], asked: ["Asked", "warn"],
};

export function DeskHistoryPage() {
  const { desk } = useDesk();
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold">Coordination history</h1>
      <Card className="overflow-hidden">
        {!desk.history.length ? <Empty icon={<History size={22} />} title="No history yet">Every request to this hospital and its answer is listed here.</Empty> : (
          <ul className="divide-y divide-line">
            {desk.history.map((h, i) => {
              const [label, tone] = OUTCOME[h.outcome] ?? [h.outcome, "warn"];
              return (
                <motion.li key={h.id + h.outcome + i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-5 py-3 text-sm">
                  <span className="w-28 tabular-nums text-muted">{day(h.t)}, {clock(h.t)}</span>
                  <b>{h.id}</b>
                  <span className="min-w-40 flex-1">{h.category ? CATEGORY[h.category] : "Accident"} · <span className="text-muted">{h.place}</span></span>
                  {h.why && <span className="text-[13px] text-muted">{h.why}</span>}
                  <Badge tone={tone}>{label}</Badge>
                </motion.li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}
