/* Everything an operator can see and do about one incident. */
import { AnimatePresence, motion } from "framer-motion";
import { Ambulance, Building2, Check, GitMerge, Navigation, Phone, ShieldAlert, Sparkle, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useControl } from "../../context/control";
import { useReference } from "../../context/reference";
import { staffApi } from "../../services/api";
import type { Incident } from "../../services/types";
import { ago, CATEGORY, claimPending, clock, EVENT, minutesText, OPEN, PRIORITY, SOURCE, STAGE, statusOf, toneOf, TONE_VAR, whole } from "../../utils/format";
import { dial, directions, km } from "../../utils/geo";
import { Modal } from "../common/Modal";
import { Badge, Button, buttonClass, cx, DemoTag, Segmented, Select } from "../common/ui";

const Section = ({ title, icon, children, action }: { title: string; icon?: ReactNode; children: ReactNode; action?: ReactNode }) => (
  <section className="border-t border-line px-4 py-4">
    <div className="mb-2.5 flex items-center gap-2">
      <span className="text-muted">{icon}</span><h3 className="text-sm font-bold">{title}</h3><span className="ml-auto">{action}</span>
    </div>
    {children}
  </section>
);

/* Open accidents close in place and time: probably the same crash reported twice. */
export function duplicatesOf(i: Incident, all: Incident[]) {
  if (!OPEN.includes(i.status)) return [];
  return all.filter(o => o.id !== i.id && OPEN.includes(o.status) && km(i, o) < 1.5 && Math.abs(o.events[0].t - i.events[0].t) < 3600);
}

export function CameraClip({ incident }: { incident: Incident }) {
  const info = incident.detail.clip;
  const [frame, setFrame] = useState(0);
  useEffect(() => {
    if (!info) return;
    const timer = setInterval(() => setFrame(f => (f + 1) % info.frames), 1000 / info.fps);
    return () => clearInterval(timer);
  }, [info?.frames, info?.fps, incident.id]);
  if (!info) return null;
  return <img src={`/clips/${incident.id}/${frame}.jpg`} alt="Clip from the camera, faces and number plates blurred" className="w-full rounded-2xl border border-line bg-raised" />;
}

export function IncidentPanel({ incident: i, onClose, onSelect }: { incident: Incident; onClose?: () => void; onSelect?: (id: string) => void }) {
  const { state, run } = useControl();
  const open = OPEN.includes(i.status);
  const claim = i.turned_away.findIndex(c => c.state === "pending");
  const duplicates = duplicatesOf(i, state.incidents);
  const [why, setWhy] = useState(Object.keys(state.refusal_reasons)[0]);
  const [busy, setBusy] = useState("");
  const [closing, setClosing] = useState(false);
  const act = async (name: string, action: () => Promise<unknown>, done?: string) => { setBusy(name); await run(action, done); setBusy(""); };

  return (
    <div className="bg-surface">
      <div className="px-4 pb-3 pt-4">
        <div className="flex items-start gap-3">
          <span className="mt-1.5 size-3 shrink-0 rounded-full" style={{ background: TONE_VAR[toneOf(i)] }} />
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-extrabold leading-snug">{i.place}</h2>
            <p className="text-[13px] text-muted">{[i.id, i.district, i.road && i.road !== "other" ? i.road + " road" : "", ago(i.events[0].t)].filter(Boolean).join(" · ")}</p>
          </div>
          {onClose && <button type="button" onClick={onClose} aria-label="Close details" className="grid size-9 shrink-0 place-items-center rounded-full text-muted hover:bg-raised"><X size={18} /></button>}
        </div>
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          <Badge tone={toneOf(i)} dot>{statusOf(i)}</Badge>
          <Badge tone={i.priority === "high" ? "danger" : i.priority === "medium" ? "warn" : "muted"}>{PRIORITY[i.priority]} severity</Badge>
          {i.sources.map(s => <Badge key={s} tone="accent">{SOURCE[s] ?? s}</Badge>)}
          {i.category && <Badge>{CATEGORY[i.category]}</Badge>}
        </div>

        <AnimatePresence mode="wait">
          <motion.div key={i.status + claim} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="mt-3.5">
            {claim >= 0 ? (
              <div className="rounded-2xl bg-danger/10 p-3.5">
                <p className="text-sm font-bold text-danger">Turned away at {i.turned_away[claim].name}</p>
                <p className="text-[13px]">{i.turned_away[claim].reason}, said at the gate at {clock(i.turned_away[claim].t)}. Check before it affects others.</p>
                <div className="mt-2.5 flex flex-wrap gap-2">
                  <Button size="sm" variant="danger" loading={busy === "yes"} onClick={() => void act("yes", () => staffApi.decide(i.id, claim, true), "Hospital no longer offered for this")}>Confirm: stop offering it</Button>
                  <Button size="sm" variant="outline" loading={busy === "no"} onClick={() => void act("no", () => staffApi.decide(i.id, claim, false))}>Could not confirm</Button>
                </div>
              </div>
            ) : i.status === "alert" ? (
              <div className="rounded-2xl bg-danger/10 p-3.5">
                <p className="text-sm font-bold text-danger">A camera saw a possible crash. Watch the clip first.</p>
                <div className="mt-2.5 grid grid-cols-2 gap-2">
                  <Button variant="danger" loading={busy === "confirm"} icon={<Check size={17} />} onClick={() => void act("confirm", () => staffApi.confirm(i.id), "Confirmed: ambulance assigned")}>Confirm it is real</Button>
                  <Button variant="outline" loading={busy === "reject"} icon={<X size={17} />} onClick={() => void act("reject", () => staffApi.reject(i.id), "Marked as false alarm")}>False alarm</Button>
                </div>
              </div>
            ) : i.status === "accepted" ? (
              <Button block loading={busy === "arrived"} icon={<Check size={17} />} onClick={() => void act("arrived", () => staffApi.arrived(i.id), "Case closed: reached the hospital")}>Mark as arrived</Button>
            ) : i.status === "no_hospital" ? (
              <p className="rounded-2xl bg-danger/10 p-3.5 text-sm font-bold text-danger">{i.reason}</p>
            ) : null}
          </motion.div>
        </AnimatePresence>

        {open && i.status !== "alert" && (
          <div className="mt-2 text-right">
            {closing ? (
              <span className="inline-flex flex-wrap items-center justify-end gap-2 text-[13px]">
                Close this as a false report?
                <Button size="sm" variant="danger" loading={busy === "false"} onClick={() => void act("false", () => staffApi.reject(i.id), "Closed as a false report")}>Yes, close it</Button>
                <Button size="sm" variant="ghost" onClick={() => setClosing(false)}>Keep it</Button>
              </span>
            ) : <button type="button" onClick={() => setClosing(true)} className="text-[13px] font-semibold text-muted hover:text-danger">Close as false report</button>}
          </div>
        )}

        {duplicates.length > 0 && (
          <div className="mt-3 rounded-2xl border border-dashed border-accent/60 bg-accent/6 p-3.5">
            <p className="flex items-center gap-2 text-sm font-bold"><GitMerge size={16} className="text-accent" />Possible duplicate</p>
            {duplicates.map(o => (
              <div key={o.id} className="mt-2 flex items-center gap-2">
                <button type="button" className="min-w-0 flex-1 text-left text-[13px]" onClick={() => onSelect?.(o.id)}>
                  <b>{o.id}</b> · {Math.round(km(i, o) * 1000)} m away · {SOURCE[o.source]}
                </button>
                <Button size="sm" variant="outline" loading={busy === "merge" + o.id}
                  onClick={() => void act("merge" + o.id, () => staffApi.merge(i.id, o.id), `${o.id} merged into ${i.id}`)}>Merge into {i.id}</Button>
              </div>
            ))}
          </div>
        )}
        {i.merged_from?.length ? <p className="mt-2 text-[13px] text-muted">Includes reports merged from {i.merged_from.join(", ")}.</p> : null}
      </div>

      {open && i.status !== "alert" && <HospitalSection incident={i} why={why} setWhy={setWhy} act={act} busy={busy} />}
      {open && i.status !== "alert" && <UnitSection incident={i} act={act} />}
      {["confirmed", "asking", "no_hospital"].includes(i.status) && <Questions incident={i} />}

      <Section title={i.reports.length > 1 ? `${i.reports.length} reports of this accident` : "What was reported"} icon={<ShieldAlert size={16} />}>
        <ul className="space-y-1.5 text-[13px]">
          {i.reports.map((r, n) => (
            <li key={n} className="flex gap-2">
              <time className="shrink-0 tabular-nums text-muted">{clock(r.t)}</time>
              <span>{[SOURCE[r.source] ?? r.source, r.injured ? r.injured + " hurt" : "", r.vehicles || "", r.note ? `“${r.note}”` : ""].filter(Boolean).join(", ")}</span>
            </li>
          ))}
        </ul>
        {i.detail.raised_by === "button" && <p className="mt-2 text-[13px] text-muted">Raised by hand for practice. No video was analysed.</p>}
        {i.detail.vehicles !== undefined && (
          <p className="mt-2 text-[13px]">Camera saw {i.detail.vehicles} vehicles{i.detail.two_wheeler ? ", a two-wheeler" : ""}{i.detail.person_down ? ", a person on the ground" : ""}. It can be wrong.</p>
        )}
        {i.detail.clip && <div className="mt-3"><CameraClip incident={i} /></div>}
        {!!i.media?.length && (
          <div className="mt-3 space-y-2">
            {i.media.map(m => m.kind === "image" ? <img key={m.file} src={`/media/${i.id}/${m.file}`} alt="Photo from the scene" className="w-full rounded-2xl" />
              : m.kind === "video" ? <video key={m.file} src={`/media/${i.id}/${m.file}`} controls className="w-full rounded-2xl" />
                : <audio key={m.file} src={`/media/${i.id}/${m.file}`} controls className="w-full" />)}
            <p className="text-xs text-muted">Sent from the scene. Not checked; faces and voices are not hidden.</p>
          </div>
        )}
        {i.coming && <p className="mt-2 text-[13px] font-semibold text-accent">Coming by {state.vehicles[i.coming.vehicle] ?? i.coming.vehicle}{i.position ? ", sharing position" : ""}.</p>}
      </Section>

      <Section title="Timeline">
        <ol className="space-y-0">
          {i.events.map((e, n) => {
            const [label, tone] = EVENT[e.what] ?? [e.what, "muted"];
            return (
              <li key={n} className="relative flex gap-3 pb-3 text-[13px] last:pb-0">
                {n < i.events.length - 1 && <span className="absolute left-[5px] top-4 h-full w-px bg-line" />}
                <span className="relative mt-1 size-[11px] shrink-0 rounded-full border-2 border-surface" style={{ background: TONE_VAR[tone] }} />
                <span className="min-w-0 flex-1"><b className="font-semibold">{label}</b>{e.note && <span className="block text-muted">{e.note}</span>}</span>
                <time className="shrink-0 tabular-nums text-muted">{clock(e.t)}</time>
              </li>
            );
          })}
        </ol>
      </Section>
    </div>
  );
}

function HospitalSection({ incident: i, why, setWhy, act, busy }:
  { incident: Incident; why: string; setWhy: (v: string) => void; act: (n: string, a: () => Promise<unknown>, d?: string) => Promise<void>; busy: string }) {
  const { state } = useControl();
  const names = useReference(s => s.places);
  const door = i.asking;
  const refused = i.refused.map(r => ({ name: names.find(p => p.id === r.id)?.name ?? r.id, why: r.why }));
  const others = (i.ranking ?? []).filter(r => r.id !== door?.id);

  return (
    <Section title="Hospital coordination" icon={<Building2 size={16} />}>
      {!door ? (
        <p className="text-[13px] text-muted">{i.reason || "No hospital has been asked yet. Answer the three questions below to choose one."}</p>
      ) : (
        <div className="rounded-2xl border border-line p-3.5">
          <div className="flex items-center justify-between gap-2">
            {i.status === "accepted" ? <Badge tone="good"><Check size={13} />Accepted</Badge> : <Badge tone="warn" dot>Waiting for an answer</Badge>}
            <span className="font-display font-extrabold tabular-nums">{minutesText(door)}</span>
          </div>
          <p className="mt-2 font-bold">{door.name}</p>
          <p className="text-[13px] text-muted">{i.reason}</p>
          <p className="mt-1 text-[13px] text-muted">{door.checked_on ? `Capabilities checked by phone on ${door.checked_on}` : "Not checked by phone: capabilities unknown"}</p>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {door.phone ? <a href={dial(door.phone)} className={buttonClass("outline", "sm")}><Phone size={14} />{door.phone}</a> : <span className="text-[13px] text-muted">No number on the map</span>}
            <a href={directions(door)} target="_blank" rel="noreferrer" className={buttonClass("outline", "sm")}><Navigation size={14} />Route</a>
          </div>
          {i.status === "asking" && (
            <div className="mt-3 space-y-2 border-t border-line pt-3">
              <p className="text-[13px] font-semibold">Record what they said on the phone</p>
              <Button block size="sm" loading={busy === "take"} onClick={() => void act("take", () => staffApi.reply(i.id, door.id, true), "Recorded: they will receive")}>They can take them</Button>
              <div className="flex gap-2">
                <Select aria-label="Why they cannot" value={why} onChange={e => setWhy(e.target.value)} className="!h-9 !text-[13px]">
                  {Object.entries(state.refusal_reasons).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </Select>
                <Button size="sm" variant="outline-danger" className="shrink-0" loading={busy === "cannot"} onClick={() => void act("cannot", () => staffApi.reply(i.id, door.id, false, why), "Asking the next hospital")}>They cannot</Button>
              </div>
            </div>
          )}
        </div>
      )}
      {i.backup && <p className="mt-2 text-[13px]"><b className="text-warn">Backup:</b> {i.backup.name}, {minutesText(i.backup)}</p>}
      {refused.length > 0 && <ul className="mt-2 space-y-1 text-[13px]">{refused.map((r, n) => <li key={n}><Badge tone="danger">Unable</Badge> {r.name}: {r.why}</li>)}</ul>}
      {others.length > 0 && (
        <details className="group mt-3">
          <summary className="cursor-pointer text-[13px] font-semibold text-accent">Compare {others.length} other hospitals</summary>
          <ul className="mt-2 divide-y divide-line rounded-2xl border border-line">
            {others.map(r => (
              <li key={r.id} className="flex items-center gap-2 p-2.5 text-[13px]">
                <span className="min-w-0 flex-1">
                  <b className="block truncate">{r.name}</b>
                  <span className="text-muted">{whole(r.minutes)} min · {LEVEL[r.level]} · score {r.score}</span>
                </span>
                <Button size="sm" variant="soft" loading={busy === r.id} onClick={() => void act(r.id, () => staffApi.redirect(i.id, r.id), "Now asking " + r.name)}>Ask</Button>
              </li>
            ))}
          </ul>
          <p className="mt-1.5 text-xs text-muted">Score: travel 50, capability 30, confirmed receiving 10, recent check 10. It only orders this list.</p>
        </details>
      )}
    </Section>
  );
}

export const LEVEL: Record<string, string> = { checked_yes: "checked: can treat", checked_no: "checked: cannot", likely: "likely (major, unchecked)", unknown: "unchecked" };

function UnitSection({ incident: i, act }: { incident: Incident; act: (n: string, a: () => Promise<unknown>, d?: string) => Promise<void> }) {
  const { state } = useControl();
  const [picking, setPicking] = useState(false);
  const unit = i.progress;
  const free = state.ambulances.filter(a => !a.busy).map(a => ({ ...a, km: km(i, a) })).sort((a, b) => a.km - b.km).slice(0, 8);
  return (
    <Section title="Ambulance" icon={<Ambulance size={16} />} action={<DemoTag>Simulated fleet</DemoTag>}>
      <div className="flex items-center gap-3">
        <p className="min-w-0 flex-1 text-[13px]">
          {i.ambulance ? <><b className="block text-sm">{i.ambulance.name} · {i.ambulance.kind}</b>
            <span className="text-muted">{unit ? STAGE[unit.stage] : "Assigned"}{unit?.minutes_left ? `, ${whole(unit.minutes_left)} min` : ""}</span></>
            : <span className="text-danger">No ambulance assigned. Call 112.</span>}
        </p>
        <Button size="sm" variant="outline" onClick={() => setPicking(true)}>{i.ambulance ? "Change" : "Assign"}</Button>
      </div>
      <Modal open={picking} onClose={() => setPicking(false)} title={`Send an ambulance to ${i.id}`}>
        <p className="mb-3 text-[13px] text-muted">Nearest free units by straight-line distance. The fleet is simulated: no real ambulance is contacted.</p>
        <ul className="space-y-2">
          {free.map(a => (
            <li key={a.id} className="flex items-center gap-3 rounded-2xl border border-line p-3">
              <span className={cx("rounded-full px-2 py-1 text-[11px] font-bold", a.kind === "ALS" ? "bg-danger/12 text-danger" : "bg-raised text-muted")}>{a.kind}</span>
              <span className="min-w-0 flex-1"><b className="block truncate text-sm">{a.name}</b><span className="text-xs text-muted">{a.km.toFixed(1)} km</span></span>
              <Button size="sm" onClick={() => { setPicking(false); void act("unit", () => staffApi.assign(i.id, a.id), a.name + " assigned"); }}>Send</Button>
            </li>
          ))}
          {!free.length && <li className="text-sm text-muted">Every unit is busy.</li>}
        </ul>
      </Modal>
    </Section>
  );
}

/* What a 112 caller says, typed in for them. The answers choose the hospital. */
function Questions({ incident: i }: { incident: Incident }) {
  const { run } = useControl();
  const [answers, setAnswers] = useState<Record<string, string>>(i.answers ?? {});
  const [busy, setBusy] = useState(false);
  const rows: [string, string][] = [["breathing", "Hard to breathe, or bleeding will not stop?"], ["head", "Hit head and not fully awake?"], ["bone", "Broken bone, awake?"]];
  return (
    <Section title={i.answers ? "Injury answers" : "Ask the caller"} icon={<Sparkle size={16} />}>
      <div className="space-y-2.5">
        {rows.map(([key, text]) => (
          <div key={key}>
            <p className="mb-1 text-[13px] font-medium">{text}</p>
            <Segmented id={`q-${i.id}-${key}`} label={text} value={answers[key] ?? ""} onChange={v => setAnswers({ ...answers, [key]: v })}
              options={[["yes", "Yes"], ["no", "No"], ["unsure", "Not sure"]]} />
          </div>
        ))}
      </div>
      <Button size="sm" className="mt-3" loading={busy} disabled={!Object.keys(answers).length}
        onClick={async () => { setBusy(true); await run(() => staffApi.answer(i.id, answers), "Hospital chosen from the answers"); setBusy(false); }}>
        {i.asking ? "Update and re-choose" : "Choose hospital"}
      </Button>
    </Section>
  );
}
