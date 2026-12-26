import { Building2, ChartColumn, LayoutDashboard, Map as MapIcon, Radar, Settings2, Siren, Video } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef } from "react";
import { useOutlet, useLocation } from "react-router-dom";
import { AnimatePresence } from "framer-motion";
import { Badge, Page, Skeleton } from "../components/common/ui";
import { ControlContext, type Control } from "../context/control";
import { useNotices } from "../context/store";
import { usePoll, useTitle } from "../hooks";
import { staffApi } from "../services/api";
import type { StaffState } from "../services/types";
import { claimPending, needsPerson, OPEN } from "../utils/format";
import { StaffShell, type NavItem } from "./StaffShell";

/* Turns the differences between two states into notices. */
function useAlerts(state: StaffState | null) {
  const before = useRef<Map<string, string> | null>(null);
  useEffect(() => {
    if (!state) return;
    const push = useNotices.getState().push;
    const now = new Map(state.incidents.map(i => [i.id, i.status + (claimPending(i) ? "+claim" : "")]));
    if (before.current) for (const i of state.incidents) {
      const was = before.current.get(i.id), is = now.get(i.id)!;
      if (was === is) continue;
      const to = "/control/incidents/" + i.id, body = `${i.id} · ${i.place}`;
      if (is.endsWith("+claim")) push({ tone: "warn", title: "A hospital sent someone away: check", body, to });
      else if (i.status === "alert") push({ tone: "danger", title: "Camera alert: needs checking", body, to });
      else if (was === undefined && OPEN.includes(i.status)) push({ tone: "danger", title: "New accident", body, to });
      else if (i.status === "no_hospital") push({ tone: "danger", title: "No hospital left to ask", body, to });
      else if (i.status === "accepted") push({ tone: "good", title: "Hospital accepted", body: `${body} · ${i.asking?.name}`, to });
      else if (i.status === "arrived") push({ tone: "good", title: "Reached the hospital", body, to });
    }
    before.current = now;
  }, [state]);
}

export default function ControlRoomLayout() {
  useTitle("Control room");
  const { data: state, error, refresh } = usePoll(staffApi.state, 2000);
  useAlerts(state);
  const outlet = useOutlet();
  const key = useLocation().pathname.split("/").slice(0, 3).join("/");

  const run = useCallback(async (action: () => Promise<unknown>, done?: string) => {
    const push = useNotices.getState().push;
    try {
      await action();
      await refresh();
      if (done) push({ tone: "good", title: done });
      return true;
    } catch (e) {
      push({ tone: "warn", title: "That did not happen", body: (e as Error).message });
      await refresh();
      return false;
    }
  }, [refresh]);

  const control = useMemo<Control | null>(() => (state ? { state, run, refresh, lost: !!error } : null), [state, run, refresh, error]);
  const waiting = state?.incidents.filter(needsPerson).length ?? 0;
  const cameraAlerts = state?.incidents.filter(i => i.status === "alert").length ?? 0;

  const nav: NavItem[] = [
    { to: "/control", label: "Overview", icon: LayoutDashboard, end: true },
    { to: "/control/map", label: "Live map", icon: MapIcon },
    { to: "/control/incidents", label: "Incidents", icon: Siren, count: waiting },
    { to: "/control/cctv", label: "CCTV", icon: Video, count: cameraAlerts },
    { to: "/control/hospitals", label: "Hospitals", icon: Building2 },
    { to: "/control/analytics", label: "Analytics", icon: ChartColumn },
    { to: "/control/coverage", label: "Coverage", icon: Radar },
    ...(state?.user.role === "state" ? [{ to: "/control/admin", label: "Admin", icon: Settings2 }] : []),
  ];

  const status = (
    <div className="flex items-center gap-2 overflow-hidden max-lg:justify-end">
      <Badge tone={error ? "danger" : "good"} dot>{error ? "Connection lost" : "Live"}</Badge>
      {state && <Badge tone="muted" className="max-md:hidden">{state.period === "night" ? "Night roster" : "Day roster"}</Badge>}
      {state && !state.doctor_reviewed && <Badge tone="warn" className="max-xl:hidden">Medical rules not yet reviewed by a doctor</Badge>}
    </div>
  );

  return (
    <StaffShell sub="Control room" nav={nav} status={status}>
      {control
        ? <ControlContext.Provider value={control}><AnimatePresence mode="wait" initial={false}><Page key={key}>{outlet}</Page></AnimatePresence></ControlContext.Provider>
        : <div className="space-y-4"><Skeleton className="h-24" /><Skeleton className="h-80" />{error && <p className="text-danger">{error.message}</p>}</div>}
    </StaffShell>
  );
}
