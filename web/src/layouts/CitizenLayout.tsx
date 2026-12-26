import { AnimatePresence, motion } from "framer-motion";
import { Bot, ClipboardList, Home, LifeBuoy, MapPin, MapPinned, Siren, WifiOff } from "lucide-react";
import { useEffect } from "react";
import { NavLink, useLocation, useOutlet } from "react-router-dom";
import { cx, Page } from "../components/common/ui";
import { PillNav } from "../components/navigation/PillNav";
import { useReference } from "../context/reference";
import { usePrefs, useUi } from "../context/store";
import { useOnline, useT } from "../hooks";
import { flushQueue } from "../services/reporting";

export function CitizenLayout() {
  const t = useT();
  const outlet = useOutlet();
  const { pathname } = useLocation();
  const spot = usePrefs(s => s.spot);
  const openSos = useUi(s => s.openSos), pickPlace = useUi(s => s.setPlacePicker);
  const online = useOnline();
  const stale = useReference(s => s.stale);
  const refreshChecked = useReference(s => s.refreshChecked);

  useEffect(() => { window.scrollTo(0, 0); void refreshChecked().catch(() => {}); }, [pathname, refreshChecked]);
  useEffect(() => {
    void flushQueue();
    const timer = setInterval(() => void flushQueue(), 10000);
    window.addEventListener("online", flushQueue);
    return () => { clearInterval(timer); window.removeEventListener("online", flushQueue); };
  }, []);

  const nav = [["/app", Home, t("home")], ["/app/nearby", MapPinned, t("nearby")], ["/app/assistant", Bot, t("assistant")],
    ["/app/reports", ClipboardList, t("my_reports")], ["/app/help", LifeBuoy, t("help")]] as const;
  const under = ["nav_home_sub", "nav_nearby_sub", "nav_assistant_sub", "nav_reports_sub", "nav_help_sub"];
  const sections = nav.map(([to, , label], i) => ({ to, label, sub: t(under[i]), end: to === "/app" }));

  return (
    <div className="min-h-dvh pb-28 lg:pb-10">
      <PillNav sections={sections} homeTo="/app">
        <button type="button" onClick={() => pickPlace(true)}
          className="flex h-10 min-w-0 items-center gap-1.5 rounded-full bg-raised px-3 text-[13px] font-semibold hover:bg-line lg:max-w-40">
          <MapPin size={16} className="shrink-0 text-danger" />
          <span className="truncate">{spot?.name || t("set_location")}</span>
        </button>
      </PillNav>

      {(!online || stale) && (
        <div role="status" className="flex items-center justify-center gap-2 bg-warn/12 px-4 py-2 text-center text-[13px] font-semibold text-warn">
          <WifiOff size={15} />{t("offline_banner")}
          <a href="tel:108" className="underline">{t("call_108")}</a>
        </div>
      )}

      <main className="mx-auto max-w-6xl px-4 pt-5">
        <AnimatePresence mode="wait" initial={false}>
          <Page key={pathname}>{outlet}</Page>
        </AnimatePresence>
        <p className="mt-8 text-center text-xs text-muted">{t("prototype")} · {t("simulated")}</p>
      </main>

      <nav aria-label="Main" className="panel fixed inset-x-3 bottom-[calc(0.6rem+env(safe-area-inset-bottom))] z-[1000] mx-auto max-w-md rounded-[30px] shadow-float lg:hidden">
        <div className="mx-auto grid max-w-md grid-cols-5 items-end px-1">
          {[nav[0], nav[1], null, nav[2], nav[3]].map(item => item === null ? (
            <button key="sos" type="button" onClick={openSos} aria-label={t("sos_open")} className="relative -mt-7 mb-1.5 flex flex-col items-center">
              <motion.span whileTap={{ scale: 0.9 }} className="grid size-16 place-items-center rounded-full border-4 border-bg bg-[#c62f3b] text-white shadow-[0_10px_30px_-6px_rgba(198,47,59,0.75)]">
                <Siren size={26} />
              </motion.span>
              <span className="mt-0.5 text-[11px] font-extrabold text-danger">{t("sos")}</span>
            </button>
          ) : (() => {
            const [to, Icon, label] = item;
            return (
              <NavLink key={to} to={to} end={to === "/app"} className={({ isActive }) => cx("flex min-h-16 flex-col items-center justify-center gap-1 text-[11px] font-semibold", isActive ? "text-accent" : "text-muted")}>
                <Icon size={21} />{label}
              </NavLink>
            );
          })())}
        </div>
      </nav>
    </div>
  );
}
