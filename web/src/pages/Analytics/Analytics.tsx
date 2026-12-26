/* Counts from recorded incidents, or from SYNTHETIC practice history. The two are never mixed. */
import { useMemo, useState } from "react";
import { ChartCard, Columns, Rows, Trend, type Datum } from "../../components/charts/charts";
import { Badge, Button, Card, DemoTag, Segmented, Select, Skeleton, Stat } from "../../components/common/ui";
import { RoadMap } from "../../components/maps/RoadMap";
import { useControl } from "../../context/control";
import { usePoll } from "../../hooks";
import { staffApi } from "../../services/api";
import type { SeriesPoint } from "../../services/types";
import { day, duration, PRIORITY, SOURCE } from "../../utils/format";

type Range = "1" | "7" | "90" | "all";
type Tab = "time" | "places" | "kinds";

const median = (values: number[]) => {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b), mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : Math.round((sorted[mid - 1] + sorted[mid]) / 2);
};
const count = <T,>(rows: T[], key: (r: T) => string) => rows.reduce((m, r) => m.set(key(r), (m.get(key(r)) ?? 0) + 1), new Map<string, number>());

function overTime(rows: SeriesPoint[], range: Range): Datum[] {
  const now = Date.now() / 1000;
  const first = rows.reduce((min, r) => Math.min(min, r.t), now);
  const days = range === "all" ? Math.max(1, Math.ceil((now - first) / 86400)) : Number(range);
  const step = days <= 1 ? 3600 : days <= 30 ? 86400 : 7 * 86400;
  const bins = days <= 1 ? 24 : Math.ceil((days * 86400) / step);
  return Array.from({ length: bins }, (_, i) => {
    const from = now - (bins - i) * step, to = from + step;
    return {
      label: step === 3600 ? new Date(to * 1000).getHours() + ":00" : day(from + step / 2),
      value: rows.filter(r => r.t > from && r.t <= to).length,
    };
  });
}

export default function Analytics() {
  const { state, run } = useControl();
  const { data, refresh } = usePoll(staffApi.analytics, 8000);
  const [set, setSet] = useState<"recorded" | "practice">("recorded");
  const [range, setRange] = useState<Range>("all");
  const [district, setDistrict] = useState("");
  const [source, setSource] = useState("");
  const [priority, setPriority] = useState("");
  const [tab, setTab] = useState<Tab>("time");

  const practising = set === "practice";
  const rows = useMemo(() => {
    const after = range === "all" ? 0 : Date.now() / 1000 - Number(range) * 86400;
    return (data?.series ?? []).filter(r => r.synthetic === practising && r.t >= after
      && (!district || r.district === district) && (!source || r.source === source) && (!priority || r.priority === priority));
  }, [data, practising, range, district, source, priority]);

  if (!data) return <div className="space-y-4"><Skeleton className="h-24" /><Skeleton className="h-72" /></div>;

  const districts = [...new Set(data.series.filter(r => r.synthetic === practising).map(r => r.district).filter(Boolean))].sort();
  const accepts = rows.flatMap(r => (r.accept_s === undefined ? [] : [r.accept_s]));
  const arrivals = rows.flatMap(r => (r.arrive_s === undefined ? [] : [r.arrive_s]));
  const night = rows.filter(r => { const h = new Date(r.t * 1000).getHours(); return h >= 20 || h < 6; }).length;

  const time = overTime(rows, range);
  const hours: Datum[] = Array.from({ length: 24 }, (_, h) => ({ label: String(h).padStart(2, "0"), value: rows.filter(r => new Date(r.t * 1000).getHours() === h).length }));
  const trend: Datum[] = rows.filter(r => r.accept_s !== undefined).sort((a, b) => a.t - b.t)
    .map(r => ({ label: day(r.t), value: Math.round(r.accept_s! / 6) / 10 }));
  const byDistrict: Datum[] = [...count(rows.filter(r => r.district), r => r.district)].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([label, value]) => ({ label, value }));
  const bySeverity: Datum[] = (["high", "medium", "low"] as const).map(p => ({ label: PRIORITY[p], value: rows.filter(r => r.priority === p).length, colour: `var(--sev-${p})` }));
  const bySource: Datum[] = [...count(rows.filter(r => r.source), r => r.source)].map(([k, value]) => ({ label: SOURCE[k] ?? k, value }));

  // Hotspots follow the server's rule; when both kinds exist it reports on the practice set.
  const spots = data.hotspots.filter(s => s.synthetic === practising);
  const nothing = rows.length ? undefined : practising ? "Load practice history to see how this chart behaves." : "No incidents match these filters yet.";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-extrabold">Analytics</h1>
        {practising && <Badge tone="warn">SYNTHETIC practice data, not a finding</Badge>}
        {state.user.role === "state" && (
          <Button size="sm" variant="outline" onClick={async () => { if (await run(() => staffApi.practice(data.practice ? "clear" : "load"), data.practice ? "Practice history cleared" : "Synthetic practice history loaded")) { setSet(data.practice ? "recorded" : "practice"); await refresh(); } }}>
            {data.practice ? "Clear practice history" : "Load practice history"}
          </Button>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <Segmented id="set" label="Data set" value={set} onChange={v => { setSet(v); setDistrict(""); setSource(""); setPriority(""); }}
          options={[["recorded", "Recorded"], ["practice", `Practice (${data.practice})`]]} />
        <Segmented id="range" label="Period" value={range} onChange={setRange} options={[["1", "24 hours"], ["7", "7 days"], ["90", "90 days"], ["all", "All"]]} />
        <Select aria-label="District" value={district} onChange={e => setDistrict(e.target.value)} className="!w-auto">
          <option value="">All districts</option>
          {districts.map(d => <option key={d}>{d}</option>)}
        </Select>
        {!practising && <>
          <Select aria-label="Source" value={source} onChange={e => setSource(e.target.value)} className="!w-auto">
            <option value="">All sources</option>
            {Object.entries(SOURCE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <Select aria-label="Severity" value={priority} onChange={e => setPriority(e.target.value)} className="!w-auto">
            <option value="">All severities</option>
            {Object.entries(PRIORITY).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </>}
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Incidents" value={rows.length} sub={practising ? "synthetic" : "recorded here"} />
        <Stat label="At night (8 pm to 6 am)" value={rows.length ? Math.round((night / rows.length) * 100) + "%" : "–"} />
        <Stat label="Report to hospital acceptance" value={duration(median(accepts))} sub={accepts.length ? `median of ${accepts.length}` : "no timed case"} />
        <Stat label="Report to arrival" value={duration(median(arrivals))} sub={arrivals.length ? `median of ${arrivals.length}` : "no timed case"} />
      </div>

      <Segmented id="atab" label="Charts" value={tab} onChange={setTab} options={[["time", "When"], ["places", "Where"], ["kinds", "What"]]} />

      {tab === "time" && (
        <div className="grid gap-4 xl:grid-cols-2">
          <ChartCard title="Incidents over time" data={time} unit="incidents" empty={nothing} className="xl:col-span-2">
            <Columns data={time} unit="incidents" label="Number of incidents in each period" />
          </ChartCard>
          <ChartCard title="Time of day" sub="Hour the report arrived" data={hours} unit="incidents" empty={nothing}>
            <Columns data={hours} unit="incidents" label="Incidents by hour of the day" every={2} />
          </ChartCard>
          <ChartCard title="Response time" sub="Minutes from report to hospital acceptance, case by case" data={trend} unit="min"
            empty={trend.length ? undefined : "No case has been accepted in this selection, so there is nothing to time."}>
            <Trend data={trend} unit="min" label="Minutes to acceptance for each case, oldest first" />
          </ChartCard>
        </div>
      )}

      {tab === "places" && (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <ChartCard title="By district" sub="Ten with the most" data={byDistrict} unit="incidents" empty={byDistrict.length ? undefined : nothing ?? "No district recorded."}>
            <Rows data={byDistrict} unit="incidents" label="Incidents by district" />
          </ChartCard>
          <Card className="overflow-hidden">
            <div className="flex items-center gap-2 px-4 py-3">
              <h2 className="mr-auto font-bold">Repeat spots</h2>
              {practising && <DemoTag>Synthetic</DemoTag>}
            </div>
            <div className="h-72">
              <RoadMap dots={[...rows.slice(0, 600).map((r, i) => ({ id: "p" + i, lat: r.lat, lon: r.lon, colour: "var(--accent)", radius: 3 })),
                ...spots.map((s, i) => ({ id: "h" + i, lat: s.lat, lon: s.lon, colour: "var(--danger)", radius: Math.min(16, 5 + s.count), label: `${s.count} near ${s.place}` }))]} />
            </div>
            {!spots.length ? <p className="p-4 text-sm text-muted">No spot has repeated enough to be listed (three within 500 m).</p> : (
              <ul className="max-h-48 divide-y divide-line overflow-y-auto">
                {spots.map((s, i) => <li key={i} className="flex gap-3 px-4 py-2 text-[13px]"><b className="w-6 tabular-nums">{s.count}</b><span className="min-w-0 flex-1 truncate">{s.place}</span><span className="text-muted">{Math.round(s.night_share * 100)}% at night</span></li>)}
              </ul>
            )}
          </Card>
        </div>
      )}

      {tab === "kinds" && (
        <div className="grid gap-4 xl:grid-cols-2">
          <ChartCard title="Severity" data={bySeverity} unit="incidents" empty={nothing ?? (practising ? "Practice data has no severity." : undefined)}>
            <Rows data={bySeverity} unit="incidents" label="Incidents by severity" />
          </ChartCard>
          <ChartCard title="How they were reported" data={bySource} unit="incidents" empty={bySource.length ? undefined : nothing ?? "Practice data has no source."}>
            <Rows data={bySource} unit="incidents" label="Incidents by source of the first report" />
          </ChartCard>
          <Card className="p-4">
            <h2 className="font-bold">Camera alerts</h2>
            <p className="mt-2 text-sm">{data.metrics.camera.alerts} raised, {data.metrics.camera.rejected} marked false by an operator.</p>
            <p className="mt-1 text-[13px] text-muted">The detector's accuracy has not been measured.</p>
          </Card>
          <Card className="p-4">
            <h2 className="font-bold">Wrong-door quiz</h2>
            <p className="mt-2 text-sm">{data.drill.n ? `${data.drill.correct} of ${data.drill.n} answers matched the suggestion; ${data.drill.phone_checked} rested on a phone check.` : "No one has answered it yet."}</p>
            <p className="mt-1 text-[13px] text-muted">{data.checked} hospitals have a phone check on record.</p>
          </Card>
        </div>
      )}
    </div>
  );
}
