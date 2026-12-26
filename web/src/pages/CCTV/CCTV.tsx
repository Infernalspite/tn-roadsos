/* Camera monitoring. One practice camera runs the real detector on a recorded video;
   the other slots are empty on purpose, because no live CCTV is connected. */
import { motion } from "framer-motion";
import { Camera as CameraIcon, Check, Flame, Pause, Play, Snowflake, Square, TriangleAlert, VideoOff, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, cx, DemoTag, Empty } from "../../components/common/ui";
import { CameraClip } from "../../components/emergency/IncidentPanel";
import { useControl } from "../../context/control";
import { usePoll } from "../../hooks";
import { staffApi, type CameraStats } from "../../services/api";
import type { Camera } from "../../services/types";
import { ago, statusOf, toneOf } from "../../utils/format";

export default function CCTV() {
  const { state, run } = useControl();
  const alerts = state.incidents.filter(i => i.status === "alert").sort((a, b) => b.events[0].t - a.events[0].t);
  const past = state.incidents.filter(i => i.status !== "alert" && i.sources.some(s => s.includes("camera"))).slice(-4).reverse();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold">CCTV monitoring</h1>
        <p className="text-sm text-muted">No live government feed is connected. A recorded video stands in for one camera.</p>
      </div>

      {alerts.map(i => (
        <motion.div key={i.id} initial={{ opacity: 0, y: -12 }} animate={{ opacity: 1, y: 0 }}>
          <Card className="grid gap-4 border-danger/50 p-4 md:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
            {i.detail.clip ? <CameraClip incident={i} /> : <div className="grid min-h-40 place-items-center rounded-2xl bg-raised text-sm text-muted">No clip: raised by hand for practice</div>}
            <div className="flex flex-col">
              <p className="flex items-center gap-2 font-display text-lg font-extrabold text-danger"><TriangleAlert size={20} />Possible collision</p>
              <p className="mt-1 font-semibold">{i.place}</p>
              <p className="text-sm text-muted">{i.id} · {ago(i.events[0].t)}</p>
              <p className="mt-2 text-sm">The detector only suggests. A person must watch and decide before an ambulance is sent.</p>
              <div className="mt-auto flex flex-wrap gap-2 pt-4">
                <Button variant="danger" icon={<Check size={17} />} onClick={() => void run(() => staffApi.confirm(i.id), "Confirmed: ambulance assigned")}>Confirm it is real</Button>
                <Button variant="outline" icon={<X size={17} />} onClick={() => void run(() => staffApi.reject(i.id), "Marked as false alarm")}>False alarm</Button>
                <Link to={"/control/incidents/" + i.id} className="self-center px-2 text-sm font-semibold text-accent">Details</Link>
              </div>
            </div>
          </Card>
        </motion.div>
      ))}

      <div className="grid gap-4 xl:grid-cols-2">
        {state.cameras.map(c => <Feed key={c.id} camera={c} />)}
        {[1, 2, 3].slice(0, Math.max(1, 4 - state.cameras.length)).map(n => (
          <div key={n} className="grid min-h-56 place-items-center rounded-[20px] border border-dashed border-line bg-raised/50 p-6 text-center">
            <div>
              <VideoOff size={28} className="mx-auto text-muted" />
              <p className="mt-2 font-semibold">No camera connected</p>
              <p className="text-[13px] text-muted">A slot for an authorised feed. Cameras are listed in data/tamilnadu/cameras.csv.</p>
            </div>
          </div>
        ))}
      </div>

      <Card>
        <h2 className="px-4 pt-3.5 font-bold">Earlier camera alerts</h2>
        {!past.length ? <Empty icon={<CameraIcon size={20} />} title="None yet" /> : (
          <ul className="p-2">
            {past.map(i => (
              <li key={i.id}><Link to={"/control/incidents/" + i.id} className="flex items-center gap-3 rounded-xl px-2.5 py-2 text-sm hover:bg-raised">
                <b>{i.id}</b><span className="min-w-0 flex-1 truncate text-muted">{i.place}</span><Badge tone={toneOf(i)}>{statusOf(i)}</Badge></Link></li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function Feed({ camera }: { camera: Camera }) {
  const { state, run } = useControl();
  const feed = camera.feed;
  const ready = state.detector && camera.video;
  const has = ready && !!(feed?.running || feed?.finished);
  const [frozen, setFrozen] = useState(false);
  const [heat, setHeat] = useState(false);
  const [tick, setTick] = useState(0);
  const { data: stats } = usePoll<CameraStats | null>(() => (has ? staffApi.cameraStats(camera.id) : Promise.resolve(null)), has ? 1000 : 0, camera.id + String(has));

  // One frame after another, only while the video runs and is not frozen.
  const [loaded, setLoaded] = useState(true);
  useEffect(() => {
    if (!has || frozen || !feed?.running || !loaded) return;
    const timer = setTimeout(() => { setLoaded(false); setTick(n => n + 1); }, 180);
    return () => clearTimeout(timer);
  }, [has, frozen, feed?.running, loaded]);

  const length = feed?.duration ?? 0, at = feed?.seconds ?? 0;
  const top = stats ? Math.max(1, ...stats.heat.flat()) : 1;

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 px-4 py-3">
        <h2 className="min-w-0 flex-1 truncate font-bold">{camera.name}</h2>
        <Badge tone={feed?.running ? "good" : "muted"} dot={feed?.running}>{feed?.running ? "Analysing" : feed?.finished ? "Video ended" : ready ? "Stopped" : "Unavailable"}</Badge>
        <DemoTag>Recorded video</DemoTag>
      </div>
      <div className="relative aspect-video bg-[#05080f]">
        {has ? (
          <img src={`/frame/${camera.id}.jpg?t=${tick}`} alt={`Latest analysed frame from ${camera.name}, with boxes around people and vehicles`}
            onLoad={() => setLoaded(true)} onError={() => setTimeout(() => setLoaded(true), 500)} className="h-full w-full object-contain" />
        ) : (
          <div className="grid h-full place-items-center px-6 text-center text-sm text-white/70">
            {!state.detector ? "The detector is not installed: see README, Camera detector." : !camera.video ? "No video file for this camera."
              : feed?.error ?? "Press Start to analyse this camera's recorded video."}
          </div>
        )}
        {has && heat && stats && (
          <div aria-hidden className="pointer-events-none absolute inset-0 grid" style={{ gridTemplateColumns: `repeat(${stats.heat[0]?.length || 1}, 1fr)` }}>
            {stats.heat.flat().map((v, i) => <span key={i} style={{ background: `rgba(255,88,40,${(v / top) * 0.55})` }} />)}
          </div>
        )}
        <div className="absolute inset-x-0 bottom-0 h-1 bg-white/15"><div className="h-full bg-accent transition-[width] duration-700" style={{ width: length ? Math.min(100, (at / length) * 100) + "%" : "0" }} /></div>
      </div>

      <div className="grid grid-cols-3 gap-px bg-line text-center sm:grid-cols-6">
        {([["People now", stats?.now.person], ["Two-wheelers now", stats?.now.two_wheeler], ["Other vehicles now", stats?.now.vehicle],
          ["Most at once", stats?.most_at_once], ["Stopped", stats?.stood], ["Alerts", stats?.alerts]] as const).map(([label, value]) => (
          <div key={label} className="bg-surface px-2 py-2.5">
            <p className="font-display text-xl font-extrabold tabular-nums">{value ?? "–"}</p>
            <p className="text-[11px] leading-tight text-muted">{label}</p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2 p-3">
        {feed?.running
          ? <Button size="sm" variant="soft" icon={<Square size={14} />} onClick={() => void run(() => staffApi.camera(camera.id, "stop"))}>Stop</Button>
          : <Button size="sm" disabled={!ready} icon={<Play size={14} />} onClick={() => void run(() => staffApi.camera(camera.id, "start"))}>Start analysis</Button>}
        <Button size="sm" variant="outline" disabled={!has} aria-pressed={frozen} icon={frozen ? <Pause size={14} /> : <Snowflake size={14} />} onClick={() => setFrozen(!frozen)}>{frozen ? "Unfreeze" : "Freeze frame"}</Button>
        <Button size="sm" variant="outline" disabled={!has} aria-pressed={heat} icon={<Flame size={14} />} onClick={() => setHeat(!heat)} className={cx(heat && "!border-accent")}>Busy areas</Button>
        <Button size="sm" variant="ghost" className="ml-auto" icon={<TriangleAlert size={14} />}
          onClick={() => void run(() => staffApi.report(camera.lat, camera.lon, { source: "camera" }), "Practice alert raised")}>Raise a practice alert</Button>
      </div>
      <p className="px-4 pb-3 text-xs text-muted">The crash rule answers yes or no. It gives no confidence score, so none is shown.</p>
    </Card>
  );
}
