import { Activity, Ambulance, Building2, CircleAlert, Clock, ListChecks, Siren, ChevronRight } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, buttonClass, Card, Empty, Stat } from "../../components/common/ui";
import { fleetPins, incidentPins } from "../../components/maps/ops";
import { RoadMap } from "../../components/maps/RoadMap";
import { ArrangeButton, ArrangeGrid, useArrange, type Tile } from "../../components/motion/Arrange";
import { useControl } from "../../context/control";
import { usePoll } from "../../hooks";
import { staffApi } from "../../services/api";
import { ago, claimPending, duration, EVENT, needsPerson, OPEN, statusOf, toneOf, TONE_VAR } from "../../utils/format";

export default function Overview() {
  const { state } = useControl();
  const go = useNavigate();
  const [picked, setPicked] = useState<string | null>(null);
  const { data: analytics } = usePoll(staffApi.analytics, 10000);
  const all = state.incidents;
  const count = (status: string) => all.filter(i => i.status === status).length;
  const active = all.filter(i => OPEN.includes(i.status));
  const waiting = all.filter(needsPerson).sort((a, b) => b.events[0].t - a.events[0].t);
  const dispatched = state.ambulances.filter(a => a.busy).length;
  const activity = all.flatMap(i => i.events.map(e => ({ ...e, id: i.id, place: i.place }))).sort((a, b) => b.t - a.t).slice(0, 9);
  const accept = analytics?.metrics.to_accept, arrive = analytics?.metrics.to_arrive;
  const tilesState = useArrange("control");
  const tiles: Tile[] = [
    { id: "all", node: <Stat label="Incidents recorded" value={all.length} icon={<ListChecks size={18} />} onClick={() => go("/control/incidents?show=all")} /> },
    { id: "active", node: <Stat label="Active now" value={active.length} tone="accent" icon={<Activity size={18} />} onClick={() => go("/control/incidents")} /> },
    { id: "waiting", node: <Stat label="Need a person" value={waiting.length} tone="danger" icon={<CircleAlert size={18} />} onClick={() => go("/control/incidents?show=check")} /> },
    { id: "out", node: <Stat label="Ambulances out" value={dispatched} tone="warn" icon={<Ambulance size={18} />} sub={`of ${state.ambulances.length} simulated`} onClick={() => go("/control/map")} /> },
    { id: "accepted", node: <Stat label="Hospitals accepted" value={count("accepted")} tone="good" icon={<Building2 size={18} />} sub={`${count("asking")} asked, ${count("no_hospital")} without one`} onClick={() => go("/control/hospitals")} /> },
    { id: "time", node: <Stat label="Time to acceptance" value={duration(accept?.seconds)} icon={<Clock size={18} />}
      sub={accept?.n ? `median of ${accept.n} case${accept.n > 1 ? "s" : ""}${arrive?.seconds ? ` · arrival ${duration(arrive.seconds)}` : ""}` : "no accepted case yet"} onClick={() => go("/control/analytics")} /> },
  ];

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold">Overview</h1>
        <ArrangeButton state={tilesState} />
      </div>
      <ArrangeGrid tiles={tiles} state={tilesState} className="grid grid-cols-2 gap-3 md:grid-cols-3 2xl:grid-cols-6 [&_[data-tile]>div>div]:h-full" />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <h2 className="font-bold">Live picture</h2>
            <Link to="/control/map" className="text-[13px] font-semibold text-accent">Open live map</Link>
          </div>
          <div className="h-[26rem]">
            <RoadMap pins={[...fleetPins(state, true), ...incidentPins(all, picked, id => { setPicked(id); go("/control/incidents/" + id); })]} />
          </div>
        </Card>

        <div className="space-y-5">
          <Card>
            <h2 className="px-4 pb-1 pt-3.5 font-bold">Waiting for you</h2>
            <ul className="max-h-64 overflow-y-auto p-2">
              <AnimatePresence initial={false}>
                {waiting.map(i => (
                  <motion.li key={i.id} layout initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -30 }}>
                    <Link to={"/control/incidents/" + i.id} className="flex items-center gap-3 rounded-2xl px-2.5 py-2.5 hover:bg-raised">
                      <span className="grid size-10 shrink-0 place-items-center rounded-xl" style={{ color: TONE_VAR[toneOf(i)], background: `color-mix(in srgb, ${TONE_VAR[toneOf(i)]} 12%, transparent)` }}><Siren size={18} /></span>
                      <span className="min-w-0 flex-1"><b className="block truncate text-sm">{i.place}</b><span className="text-xs text-muted">{i.id} · {ago(i.events[0].t)}</span></span>
                      <Badge tone="danger">{claimPending(i) ? "Check claim" : statusOf(i)}</Badge>
                    </Link>
                  </motion.li>
                ))}
              </AnimatePresence>
              {!waiting.length && <Empty icon={<ListChecks size={22} />} title="Nothing is waiting"><span>Camera alerts and unresolved cases appear here.</span></Empty>}
            </ul>
          </Card>

          <Card>
            <h2 className="px-4 pb-1 pt-3.5 font-bold">Recent activity</h2>
            {activity.length === 0 ? (
              <Empty icon={<Activity size={22} />} title="No activity yet">
                <Link to="/app" className={buttonClass("soft", "sm")}>Send a practice report <ChevronRight size={14} /></Link>
              </Empty>
            ) : (
              <ul className="max-h-72 overflow-y-auto p-2">
                {activity.map(e => {
                  const [label, tone] = EVENT[e.what] ?? [e.what, "muted"];
                  return (
                    <li key={e.id + e.t + e.what}>
                      <Link to={"/control/incidents/" + e.id} className="flex items-center gap-3 rounded-xl px-2.5 py-2 text-[13px] hover:bg-raised">
                        <span className="size-2 shrink-0 rounded-full" style={{ background: TONE_VAR[tone] }} />
                        <span className="min-w-0 flex-1 truncate"><b>{label}</b> <span className="text-muted">· {e.id} {e.place}</span></span>
                        <time className="shrink-0 text-xs text-muted">{ago(e.t)}</time>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
