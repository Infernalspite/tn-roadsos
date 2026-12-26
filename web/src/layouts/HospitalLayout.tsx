import { AnimatePresence } from "framer-motion";
import { Bell, Building2, History } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useOutlet } from "react-router-dom";
import { Badge, Page, Select, Skeleton } from "../components/common/ui";
import { useNotices } from "../context/store";
import { usePoll, useTitle } from "../hooks";
import { staffApi } from "../services/api";
import { CATEGORY } from "../utils/format";
import type { DeskContext } from "../pages/Hospital/Desk";
import { StaffShell } from "./StaffShell";

export default function HospitalLayout() {
  useTitle("Hospital desk");
  const [chosen, setChosen] = useState("");
  const { data: desk, error, refresh } = usePoll(() => staffApi.desk(chosen), 2000, chosen);
  const { pathname } = useLocation();

  // A request this screen has not shown before raises a notice (and a sound, when switched on).
  const known = useRef<{ hospital: string; ids: Set<string> } | null>(null);
  useEffect(() => {
    if (!desk) return;
    const hospital = desk.hospital?.id ?? "";
    if (known.current?.hospital === hospital)
      for (const r of desk.requests) if (!known.current.ids.has(r.id) && r.status === "asking")
        useNotices.getState().push({ tone: "danger", title: "Can you receive a patient?", body: `${r.id} · ${r.category ? CATEGORY[r.category] : "Accident"}, ${Math.round(r.minutes)} min`, to: "/hospital" });
    known.current = { hospital, ids: new Set(desk.requests.map(r => r.id)) };
  }, [desk]);

  const run = useCallback(async (action: () => Promise<unknown>, done?: string) => {
    const push = useNotices.getState().push;
    try { await action(); await refresh(); if (done) push({ tone: "good", title: done }); return true; }
    catch (e) { push({ tone: "warn", title: "That did not happen", body: (e as Error).message }); await refresh(); return false; }
  }, [refresh]);
  const outlet = useOutlet({ desk, run } as DeskContext);

  const waiting = desk?.requests.filter(r => r.status === "asking").length ?? 0;
  const nav = [
    { to: "/hospital", label: "Incoming", icon: Bell, end: true, count: waiting },
    { to: "/hospital/facility", label: "Facility", icon: Building2 },
    { to: "/hospital/history", label: "History", icon: History },
  ];
  const others = desk?.waiting ?? [];

  const status = (
    <div className="flex min-w-0 items-center gap-2 max-lg:justify-end">
      <Badge tone={error ? "danger" : "good"} dot>{error ? "Connection lost" : "Live"}</Badge>
      <b className="truncate text-sm max-md:hidden">{desk?.hospital?.name}</b>
      {desk && desk.user.role !== "hospital" && others.length > 0 && (
        <Select aria-label="Switch hospital" value="" onChange={e => setChosen(e.target.value)} className="!h-9 !w-auto max-w-52 !text-[13px]">
          <option value="">{others.length} other with requests</option>
          {others.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
        </Select>
      )}
    </div>
  );

  return (
    <StaffShell sub="Hospital desk" nav={nav} status={status}>
      <div className="mx-auto max-w-5xl">
        {desk
          ? <AnimatePresence mode="wait" initial={false}><Page key={pathname}>{outlet}</Page></AnimatePresence>
          : <div className="space-y-4"><Skeleton className="h-20" /><Skeleton className="h-72" />{error && <p className="text-danger">{error.message}</p>}</div>}
      </div>
    </StaffShell>
  );
}
