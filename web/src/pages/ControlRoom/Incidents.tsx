import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, Download, GitMerge, Search, Siren } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Badge, buttonClass, Card, cx, Empty, Input, Segmented, Select } from "../../components/common/ui";
import { duplicatesOf, IncidentPanel } from "../../components/emergency/IncidentPanel";
import { useControl } from "../../context/control";
import { ago, needsPerson, OPEN, PRIORITY, SOURCE, statusOf, toneOf, TONE_VAR } from "../../utils/format";

type Show = "open" | "check" | "closed" | "all";

export default function Incidents() {
  const { state } = useControl();
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const go = useNavigate();
  const show = (params.get("show") as Show) || "open";
  const [text, setText] = useState("");
  const [severity, setSeverity] = useState("");
  const [source, setSource] = useState("");

  const words = text.trim().toLowerCase();
  const list = state.incidents
    .filter(i => show === "all" || (show === "open" ? OPEN.includes(i.status) : show === "check" ? needsPerson(i) : !OPEN.includes(i.status)))
    .filter(i => !severity || i.priority === severity)
    .filter(i => !source || i.sources.includes(source))
    .filter(i => !words || `${i.id} ${i.place} ${i.district}`.toLowerCase().includes(words))
    .sort((a, b) => Number(needsPerson(b)) - Number(needsPerson(a)) || b.events[0].t - a.events[0].t);
  const chosen = state.incidents.find(i => i.id === id);
  const pick = (next: string) => go({ pathname: "/control/incidents/" + next, search: params.toString() });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-extrabold">Incidents</h1>
        {["state", "dispatcher"].includes(state.user.role) && (
          <a href="/timeline.csv" download className={buttonClass("outline", "sm")}><Download size={15} />Timeline CSV</a>
        )}
      </div>
      <div className={cx("flex flex-wrap items-center gap-2.5", id && "max-lg:hidden")}>
        <Segmented id="show" label="Which incidents" value={show} onChange={v => setParams({ show: v }, { replace: true })}
          options={[["open", "Active"], ["check", "Needs you"], ["closed", "Closed"], ["all", "All"]]} />
        <div className="relative min-w-52 flex-1">
          <Search size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
          <Input value={text} onChange={e => setText(e.target.value)} placeholder="Search place, district or ID" aria-label="Search incidents" className="!h-11 !pl-10" />
        </div>
        <Select aria-label="Severity" value={severity} onChange={e => setSeverity(e.target.value)} className="!w-auto">
          <option value="">Any severity</option>
          {Object.entries(PRIORITY).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
        <Select aria-label="Source" value={source} onChange={e => setSource(e.target.value)} className="!w-auto">
          <option value="">Any source</option>
          {Object.entries(SOURCE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_26rem]">
        <Card className={cx("overflow-hidden", id && "max-lg:hidden")}>
          <div className="hidden grid-cols-[minmax(0,3fr)_minmax(0,2fr)_6rem_5rem] gap-3 border-b border-line px-4 py-2.5 text-xs font-semibold text-muted md:grid">
            <span>Location</span><span>Status</span><span>Severity</span><span className="text-right">Reported</span>
          </div>
          {list.length === 0 && <Empty icon={<Siren size={22} />} title="No incidents here">Reports from the public, the camera and 112 calls appear in this list.</Empty>}
          <ul>
            <AnimatePresence initial={false}>
              {list.map(i => (
                <motion.li key={i.id} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="border-b border-line last:border-0">
                  <button type="button" onClick={() => pick(i.id)} aria-current={i.id === id}
                    className={cx("grid w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5 px-4 py-3 text-left transition-colors md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)_6rem_5rem]",
                      i.id === id ? "bg-accent/10" : "hover:bg-raised")}>
                    <span className="flex min-w-0 items-center gap-3">
                      <span className="h-9 w-1 shrink-0 rounded-full" style={{ background: TONE_VAR[toneOf(i)] }} />
                      <span className="min-w-0">
                        <b className="block truncate text-sm">{i.place}</b>
                        <span className="flex items-center gap-1.5 text-xs text-muted">{i.id} · {SOURCE[i.source]}
                          {duplicatesOf(i, state.incidents).length > 0 && <span className="inline-flex items-center gap-1 font-semibold text-accent"><GitMerge size={12} />duplicate?</span>}
                        </span>
                      </span>
                    </span>
                    <span className="max-md:justify-self-end"><Badge tone={toneOf(i)} dot={needsPerson(i)}>{statusOf(i)}</Badge></span>
                    <span className={cx("text-[13px] font-semibold max-md:hidden", i.priority === "high" ? "text-danger" : "text-muted")}>{PRIORITY[i.priority]}</span>
                    <span className="text-right text-xs text-muted max-md:hidden">{ago(i.events[0].t)}</span>
                  </button>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        </Card>

        <div className={cx("lg:sticky lg:top-20", !id && "max-lg:hidden")}>
          {id && <Link to={{ pathname: "/control/incidents", search: params.toString() }} className="mb-2 inline-flex items-center gap-1.5 text-sm font-semibold text-muted lg:hidden"><ArrowLeft size={16} />All incidents</Link>}
          <Card className="overflow-hidden lg:max-h-[calc(100dvh-6.5rem)] lg:overflow-y-auto">
            {chosen ? (
              <motion.div key={chosen.id} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }}>
                <Link to={"/control/map?id=" + chosen.id} className="block border-b border-line bg-raised px-4 py-2 text-center text-[13px] font-semibold text-accent">Show on the live map</Link>
                <IncidentPanel incident={chosen} onSelect={pick} />
              </motion.div>
            ) : <Empty icon={<Siren size={22} />} title={id ? "That incident is not here" : "Choose an incident"}>Verify it, send an ambulance and follow the hospital's answer.</Empty>}
          </Card>
        </div>
      </div>
    </div>
  );
}
