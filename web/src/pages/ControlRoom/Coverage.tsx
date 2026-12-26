/* Which towns are far from a hospital counted for head injuries, and what happens if one closes. */
import { useState } from "react";
import { Button, Card, DemoTag, Segmented, Skeleton } from "../../components/common/ui";
import { RoadMap } from "../../components/maps/RoadMap";
import { useControl } from "../../context/control";
import { usePoll } from "../../hooks";
import { staffApi } from "../../services/api";
import type { Coverage as Cover } from "../../services/types";
import { driveMinutes, km } from "../../utils/geo";

export default function Coverage() {
  const { state } = useControl();
  const [period, setPeriod] = useState<"day" | "night">(state.period);
  const { data } = usePoll(() => staffApi.coverage(period), 30000, period);
  const [without, setWithout] = useState<Set<string>>(new Set());
  const toggle = (id: string) => setWithout(s => { const next = new Set(s); if (next.has(id)) next.delete(id); else next.add(id); return next; });

  const far = (centres: Cover["centres"]) => (data?.towns ?? []).filter(([lat, lon]) => {
    let best = Infinity;
    for (const c of centres) best = Math.min(best, km({ lat, lon }, c));
    return driveMinutes(best) > state.T;
  });
  const left = data?.centres.filter(c => !without.has(c.id)) ?? [];
  const had = data ? far(data.centres) : [], gone = data ? far(left) : [];
  const lost = gone.filter(t => !had.includes(t)).map(t => t[2]).sort();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-extrabold">Coverage</h1>
        <DemoTag>Travel time is an estimate</DemoTag>
        <Segmented id="period" label="Roster" value={period} onChange={v => { setPeriod(v); setWithout(new Set()); }} options={[["day", "Day"], ["night", "Night"]]} />
      </div>
      {!data ? <Skeleton className="h-96" /> : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
          <Card className="h-[34rem] overflow-hidden">
            <RoadMap dots={[
              ...gone.map(([lat, lon, name], i) => ({ id: "t" + i + name, lat, lon, colour: "var(--danger)", radius: 4, label: name + ": too far" })),
              ...data.centres.map(c => ({ id: c.id, lat: c.lat, lon: c.lon, colour: without.has(c.id) ? "var(--muted)" : "var(--accent)", radius: 7, label: `${c.name} (${c.basis === "checked" ? "phone checked" : "from the map, unchecked"})` })),
            ]} />
          </Card>
          <div className="space-y-4">
            <Card className="p-4">
              <p className="font-display text-4xl font-extrabold tabular-nums text-danger">{gone.length}</p>
              <p className="text-sm text-muted">of {data.towns.length} towns are more than {state.T} minutes from a hospital counted for head injuries {period === "night" ? "at night" : "by day"}.</p>
              {without.size > 0 && (
                <p className="mt-2 text-sm font-semibold">{lost.length ? "Lose cover: " + lost.join(", ") + "." : "No town loses cover: another counted hospital is close enough."}</p>
              )}
            </Card>
            <Card>
              <div className="flex items-center justify-between gap-2 px-4 pt-3">
                <h2 className="font-bold">What if one closes?</h2>
                {without.size > 0 && <Button size="sm" variant="ghost" onClick={() => setWithout(new Set())}>Reset</Button>}
              </div>
              <p className="px-4 text-[13px] text-muted">{data.centres.length} counted: major hospitals from the map, or checked by phone.</p>
              <ul className="max-h-80 overflow-y-auto p-2">
                {data.centres.map(c => (
                  <li key={c.id}>
                    <label className="flex cursor-pointer items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px] hover:bg-raised">
                      <input type="checkbox" checked={!without.has(c.id)} onChange={() => toggle(c.id)} className="size-4 accent-[var(--accent)]" />
                      <span className={without.has(c.id) ? "text-muted line-through" : ""}>{c.name}</span>
                    </label>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
