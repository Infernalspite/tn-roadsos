/* Who can receive, what was last confirmed, and who to ring next. Nothing here is a live bed count. */
import { motion } from "framer-motion";
import { Building2, Check, Phone, PhoneCall, RotateCcw, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Modal } from "../../components/common/Modal";
import { Badge, Button, buttonClass, Card, cx, Empty, Input, Label, Segmented, Select, Skeleton } from "../../components/common/ui";
import { LEVEL } from "../../components/emergency/IncidentPanel";
import { useControl } from "../../context/control";
import { useReference } from "../../context/reference";
import { usePoll } from "../../hooks";
import { staffApi } from "../../services/api";
import type { HospitalChecks, Incident, Place, YesNo } from "../../services/types";
import { minutesText, statusOf, toneOf, whole } from "../../utils/format";
import { dial, usable } from "../../utils/geo";

export const CAPABILITY: Record<string, string> = { emergency: "Emergency room", ct: "CT scan", neuro: "Neurosurgeon", ortho: "Orthopaedic surgeon", surgeon: "General surgeon" };

export default function Hospitals() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "checks" ? "checks" : "compare";
  const { data: checks, refresh } = usePoll(staffApi.hospitals, 15000);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-extrabold">Hospital coordination</h1>
        <Segmented id="htab" label="View" value={tab} onChange={v => setParams({ tab: v }, { replace: true })}
          options={[["compare", "Open cases"], ["checks", "Directory and phone checks"]]} />
      </div>
      {tab === "compare" ? <Compare checks={checks} /> : <Directory checks={checks} onSaved={refresh} />}
    </div>
  );
}

const have = (caps: Record<string, YesNo> | undefined, cap: string, period: string) => caps?.[`${cap}_${period}`] ?? "unknown";

function Compare({ checks }: { checks: HospitalChecks | null }) {
  const { state, run } = useControl();
  const places = useReference(s => s.places);
  const open = state.incidents.filter(i => ["asking", "accepted", "no_hospital"].includes(i.status));
  const name = (id: string) => places.find(p => p.id === id)?.name ?? id;
  const set = Object.entries(state.refusals);

  return (
    <div className="space-y-4">
      {!open.length && <Card><Empty icon={<Building2 size={22} />} title="No case needs a hospital">When a case is asking a hospital, suitable hospitals are compared here.</Empty></Card>}
      {open.map(i => <Case key={i.id} incident={i} checks={checks} />)}

      <Card>
        <h2 className="px-4 pt-3.5 font-bold">Set aside after saying no</h2>
        <p className="px-4 text-[13px] text-muted">These are not offered for what they said they could not do until you restore them.</p>
        {!set.length ? <p className="px-4 py-4 text-sm text-muted">None.</p> : (
          <ul className="p-2">
            {set.map(([id, why]) => (
              <li key={id} className="flex flex-wrap items-center gap-3 rounded-xl px-2.5 py-2">
                <b className="min-w-0 flex-1 text-sm">{name(id)}</b>
                <span className="text-[13px] text-danger">{why.join(", ")}</span>
                <Button size="sm" variant="outline" icon={<RotateCcw size={14} />} onClick={() => void run(() => staffApi.restore(id), "Offered again")}>Offer again</Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function Case({ incident: i, checks }: { incident: Incident; checks: HospitalChecks | null }) {
  const { state, run } = useControl();
  const rows = i.ranking ?? [];
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center gap-2.5 border-b border-line px-4 py-3">
          <Link to={"/control/incidents/" + i.id} className="font-bold hover:text-accent">{i.id} · {i.place}</Link>
          <Badge tone={toneOf(i)} dot>{statusOf(i)}</Badge>
          {i.asking && <span className="text-sm text-muted">{i.asking.name}, {minutesText(i.asking)}</span>}
        </div>
        {!rows.length ? <p className="p-4 text-sm text-muted">{i.reason || "No comparison available."}</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[46rem] text-left text-[13px]">
              <thead className="text-xs text-muted">
                <tr><th className="px-4 py-2 font-semibold">Hospital</th><th className="px-2 py-2 font-semibold">From the spot</th><th className="px-2 py-2 font-semibold">Capability</th>
                  {Object.values(CAPABILITY).slice(0, 4).map(c => <th key={c} className="px-2 py-2 font-semibold">{c}</th>)}
                  <th className="px-2 py-2 font-semibold">Last checked</th><th className="px-4 py-2 text-right font-semibold">Receiving</th></tr>
              </thead>
              <tbody>
                {rows.map(r => {
                  const check = checks?.checks[r.id], asked = i.asking?.id === r.id;
                  return (
                    <tr key={r.id} className={cx("border-t border-line", asked && "bg-accent/8")}>
                      <td className="max-w-56 px-4 py-2.5 font-semibold">{r.name}</td>
                      <td className="px-2 tabular-nums">{whole(r.minutes)} min</td>
                      <td className="px-2">{LEVEL[r.level]}</td>
                      {Object.keys(CAPABILITY).slice(0, 4).map(cap => {
                        const value = have(check?.caps, cap, state.period);
                        return <td key={cap} className={cx("px-2 font-semibold", value === "yes" ? "text-ok" : value === "no" ? "text-danger" : "text-muted")}>{value === "unknown" ? "?" : value}</td>;
                      })}
                      <td className="px-2 text-muted">{check?.checked_on ?? "never"}</td>
                      <td className="px-4 py-1.5 text-right">
                        {asked ? <Badge tone={i.status === "accepted" ? "good" : "warn"}>{i.status === "accepted" ? "Accepted" : "Asked"}</Badge>
                          : <Button size="sm" variant="soft" onClick={() => void run(() => staffApi.redirect(i.id, r.id), "Now asking " + r.name)}>Ask instead</Button>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        <p className="border-t border-line px-4 py-2 text-xs text-muted">Capabilities show what a phone check recorded for the {state.period} roster; "?" means nobody has confirmed it.{i.coming ? " They are driving in themselves: the time beside the title is from where they are now, the table is from the accident spot." : ""}</p>
      </Card>
    </motion.div>
  );
}

function Directory({ checks, onSaved }: { checks: HospitalChecks | null; onSaved: () => Promise<void> }) {
  const places = useReference(s => s.places), districts = useReference(s => s.districts);
  const { state } = useControl();
  const { data: next, refresh } = usePoll(staffApi.callNext, 30000);
  const [text, setText] = useState("");
  const [district, setDistrict] = useState(state.user.district);
  const [checking, setChecking] = useState<Place | null>(null);
  const hospitals = useMemo(() => places.filter(p => p.kind === "hospital"), [places]);
  const words = text.trim().toLowerCase();
  const list = hospitals.filter(h => (!district || h.district === district) && (!words || (h.name + " " + h.ta).toLowerCase().includes(words)))
    .sort((a, b) => Number(!!checks?.checks[b.id]) - Number(!!checks?.checks[a.id]) || Number(usable(b)) - Number(usable(a)) || Number(b.flags.includes("major")) - Number(a.flags.includes("major")));

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-3">
        <div className="flex flex-wrap gap-2.5">
          <div className="relative min-w-56 flex-1">
            <Search size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
            <Input value={text} onChange={e => setText(e.target.value)} placeholder="Search hospitals" aria-label="Search hospitals" className="!h-11 !pl-10" />
          </div>
          <Select aria-label="District" value={district} onChange={e => setDistrict(e.target.value)} className="!w-auto">
            <option value="">All districts</option>
            {districts.map(d => <option key={d.name}>{d.name}</option>)}
          </Select>
        </div>
        <p className="text-[13px] text-muted">{list.length.toLocaleString("en-IN")} hospitals{list.length > 60 && ", first 60 shown"}</p>
        {!places.length ? <Skeleton className="h-64" /> : (
          <ul className="grid gap-2.5 md:grid-cols-2">
            {list.slice(0, 60).map(h => {
              const check = checks?.checks[h.id];
              const yes = check ? Object.keys(CAPABILITY).filter(c => check.caps[`${c}_${state.period}`] === "yes") : [];
              return (
                <li key={h.id} className="rounded-2xl border border-line bg-surface p-3.5">
                  <p className="font-semibold leading-snug">{h.name || "Unnamed hospital"}</p>
                  <p className="text-xs text-muted">{[h.district, h.flags.join(", ")].filter(Boolean).join(" · ")}</p>
                  <p className="mt-1.5 text-[13px]">
                    {check ? <><Badge tone="good"><Check size={12} />Checked {check.checked_on}</Badge> <span className="text-muted">{yes.map(c => CAPABILITY[c]).join(", ")}</span></> : <Badge>Never checked</Badge>}
                  </p>
                  <div className="mt-2.5 flex gap-2">
                    <Button size="sm" variant="outline" icon={<PhoneCall size={14} />} onClick={() => setChecking(h)}>Record a check</Button>
                    {h.phone && <a href={dial(h.phone)} className={buttonClass("ghost", "sm")}><Phone size={14} />{h.phone}</a>}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <Card className="h-fit xl:sticky xl:top-20">
        <h2 className="px-4 pt-3.5 font-bold">Ring these next</h2>
        <p className="px-4 text-[13px] text-muted">Ordered by how many towns and accidents depend on them.</p>
        <ul className="p-2">
          {!next ? <Skeleton className="m-2 h-40" /> : next.slice(0, 8).map((c, n) => (
            <li key={c.id}>
              <button type="button" onClick={() => setChecking(hospitals.find(h => h.id === c.id) ?? null)} className="flex w-full gap-3 rounded-xl px-2.5 py-2 text-left hover:bg-raised">
                <span className="grid size-6 shrink-0 place-items-center rounded-full bg-accent/12 text-xs font-bold text-accent">{n + 1}</span>
                <span className="min-w-0"><b className="block truncate text-[13px]">{c.name}</b><span className="block text-xs text-muted">{c.why}</span></span>
              </button>
            </li>
          ))}
        </ul>
      </Card>

      <CheckModal hospital={checking} last={checking ? checks?.checks[checking.id] : undefined} onClose={() => setChecking(null)}
        onSaved={async () => { await Promise.all([onSaved(), refresh()]); }} />
    </div>
  );
}

function CheckModal({ hospital, last, onClose, onSaved }:
  { hospital: Place | null; last?: HospitalChecks["checks"][string]; onClose: () => void; onSaved: () => Promise<void> }) {
  return (
    <Modal open={!!hospital} onClose={onClose} title={hospital?.name || "Phone check"} wide>
      {hospital && <CheckForm key={hospital.id} hospital={hospital} last={last} onDone={async () => { await onSaved(); onClose(); }} />}
    </Modal>
  );
}

/** A phone check by the control room, or (own) a shift check-in by the hospital itself. */
export function CheckForm({ hospital, last, onDone, own = false }: { hospital: { id: string; phone: string }; last?: { caps: Record<string, YesNo>; note?: string }; onDone: () => Promise<void>; own?: boolean }) {
  const [caps, setCaps] = useState<Record<string, YesNo>>(() => ({ ...last?.caps }));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return (
    <form className="space-y-4" onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError("");
      const all = Object.fromEntries(Object.keys(CAPABILITY).flatMap(c => ["day", "night"].map(p => [`${c}_${p}`, caps[`${c}_${p}`] ?? "unknown"])));
      try { await staffApi.check(hospital.id, all, note.trim()); await onDone(); }
      catch (err) { setError((err as Error).message); }
      setBusy(false);
    }}>
      <p className="text-sm text-muted">{own ? "Set what you can treat on each shift. Leave a line as unknown if you are not sure." : "Ring, ask each line, and record only what you are told. Leave the rest as unknown."}</p>
      {!own && hospital.phone && <a href={dial(hospital.phone)} className={buttonClass("outline", "sm")}><Phone size={14} />{hospital.phone}</a>}
      <div className="grid grid-cols-[minmax(0,1fr)_7.5rem_7.5rem] items-center gap-2 text-sm">
        <span /><b className="text-center text-xs text-muted">Day</b><b className="text-center text-xs text-muted">Night</b>
        {Object.entries(CAPABILITY).map(([cap, label]) => (
          <div key={cap} className="contents">
            <span className="font-medium">{label}</span>
            {["day", "night"].map(period => (
              <Select key={period} aria-label={`${label} at ${period}`} value={caps[`${cap}_${period}`] ?? "unknown"} onChange={e => setCaps({ ...caps, [`${cap}_${period}`]: e.target.value as YesNo })} className="!h-10 !px-2.5">
                <option value="unknown">unknown</option><option value="yes">yes</option><option value="no">no</option>
              </Select>
            ))}
          </div>
        ))}
      </div>
      <Label text={own ? "Who is checking in (your role, not your name)" : "Who you spoke to (their role, not their name)"}><Input value={note} maxLength={300} onChange={e => setNote(e.target.value)} placeholder="Duty desk, casualty" /></Label>
      {error && <p role="alert" className="text-sm font-semibold text-danger">{error}</p>}
      <Button type="submit" block size="lg" loading={busy}>{own ? "Save the check-in" : "Save the check"}</Button>
    </form>
  );
}
