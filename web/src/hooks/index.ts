import { useCallback, useEffect, useRef, useState } from "react";
import { animate, useReducedMotion } from "framer-motion";
import { UI, type Key } from "../data/i18n";
import { usePrefs } from "../context/store";
import { useReference } from "../context/reference";
import { ApiError } from "../services/api";
import { inState, nearestTown } from "../utils/geo";

/* t("key") looks in the interface wording first, then in the server's wording for the same language. */
export function useT() {
  const lang = usePrefs(s => s.lang);
  const strings = useReference(s => s.strings);
  return useCallback((key: Key | (string & {}), vars: Record<string, string | number> = {}) => {
    const text = UI[lang][key] ?? strings?.[lang]?.app[key] ?? UI.en[key] ?? strings?.en?.app[key] ?? key;
    return Object.entries(vars).reduce((out, [k, v]) => out.split("{" + k + "}").join(String(v)), text);
  }, [lang, strings]);
}

/* Asks again every `ms`. Keeps the last good answer when a request fails. */
export function usePoll<T>(fetcher: () => Promise<T>, ms: number, key: unknown = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const latest = useRef(fetcher);
  latest.current = fetcher;
  const run = useRef<() => Promise<void>>(async () => {});
  useEffect(() => {
    let alive = true, timer = 0, busy = false, ticket = 0;
    setData(null); setError(null);
    const tick = async () => {
      const mine = ++ticket;
      clearTimeout(timer);
      busy = true;
      try {
        const value = await latest.current();
        if (alive && mine === ticket) { setData(value); setError(null); }
      } catch (e) {
        if (alive && mine === ticket) setError(e as ApiError);
      } finally {
        busy = false;
        if (alive && mine === ticket && ms > 0) timer = window.setTimeout(tick, ms);
      }
    };
    run.current = tick;
    void tick();
    const wake = () => { if (!document.hidden && !busy) void tick(); };
    document.addEventListener("visibilitychange", wake);
    return () => { alive = false; clearTimeout(timer); document.removeEventListener("visibilitychange", wake); };
  }, [ms, key]);
  const refresh = useCallback(() => run.current(), []);
  return { data, error, refresh, setData };
}

export function useOnline() {
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => { window.removeEventListener("online", update); window.removeEventListener("offline", update); };
  }, []);
  return online;
}

/* Asks the phone where it is and remembers the answer. */
export function useLocate() {
  const set = usePrefs(s => s.set);
  const [state, setState] = useState<"idle" | "busy" | "blocked" | "outside">("idle");
  const locate = useCallback(() => new Promise<boolean>(done => {
    if (!navigator.geolocation) { setState("blocked"); return done(false); }
    setState("busy");
    navigator.geolocation.getCurrentPosition(
      p => {
        const at = { lat: p.coords.latitude, lon: p.coords.longitude };
        if (!inState(at)) { setState("outside"); return done(false); }
        const town = nearestTown(useReference.getState().towns, at);
        set({ spot: { ...at, name: town?.name ?? "GPS", source: "gps" } });
        setState("idle"); done(true);
      },
      () => { setState("blocked"); done(false); },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 30000 },
    );
  }), [set]);
  return { locate, state };
}

export function useCountUp(value: number) {
  const reduce = useReducedMotion();
  const [shown, setShown] = useState(reduce ? value : 0);
  const from = useRef(0);
  useEffect(() => {
    if (reduce) { setShown(value); return; }
    const controls = animate(from.current, value, { duration: 0.9, ease: "easeOut", onUpdate: v => { from.current = v; setShown(Math.round(v)); } });
    return () => controls.stop();
  }, [value, reduce]);
  return shown;
}

export function useTitle(title: string) {
  useEffect(() => { document.title = title + " · TN RoadSOS"; }, [title]);
}
