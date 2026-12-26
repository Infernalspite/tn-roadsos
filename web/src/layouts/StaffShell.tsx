/* The frame around staff screens: side navigation on a desktop, a scrolling tab bar on smaller ones. */
import { AnimatePresence, motion } from "framer-motion";
import { LogOut, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, useLocation, useNavigate, useOutlet } from "react-router-dom";
import { Logo, NoticeBell, SoundToggle, ThemeToggle } from "../components/common/controls";
import { cx, Page } from "../components/common/ui";
import { useSession } from "../context/store";
import { staffApi } from "../services/api";

export interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean; count?: number }

export function StaffShell({ sub, nav, status, children }: { sub: string; nav: NavItem[]; status?: ReactNode; children?: ReactNode }) {
  const user = useSession(s => s.user), setUser = useSession(s => s.setUser);
  const outlet = useOutlet();
  const { pathname } = useLocation();
  const go = useNavigate();
  const out = () => void staffApi.logout().finally(() => { setUser(null); go("/login"); });
  // Moving between incidents keeps the same screen, so it should not fade out and in.
  const key = pathname.split("/").slice(0, 3).join("/");

  const link = (item: NavItem, row: boolean) => (
    <NavLink key={item.to} to={item.to} end={item.end}
      className={({ isActive }) => cx("relative flex shrink-0 items-center gap-3 rounded-full font-semibold transition-colors",
        row ? "px-4 py-2.5 text-sm" : "px-3.5 py-2 text-[13px]", isActive ? "text-accent" : "text-muted hover:text-ink")}>
      {({ isActive }) => <>
        {isActive && <motion.span layoutId={row ? "side" : "tabs"} className="absolute inset-0 rounded-full bg-accent/12" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
        <item.icon size={18} className="relative" /><span className="relative">{item.label}</span>
        {!!item.count && <span className="relative ml-auto grid min-w-5 place-items-center rounded-full bg-danger px-1.5 text-[11px] font-bold text-white">{item.count}</span>}
      </>}
    </NavLink>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16.5rem_minmax(0,1fr)]">
      <aside className="panel sticky top-3 m-3 mr-0 hidden h-[calc(100dvh-1.5rem)] flex-col gap-1 rounded-[32px] p-4 shadow-float lg:flex">
        <div className="mb-5 px-1.5"><Logo to="/" sub={sub} /></div>
        <nav aria-label="Main" className="flex flex-col gap-1 overflow-y-auto">{nav.map(item => link(item, true))}</nav>
        <div className="mt-auto rounded-[22px] bg-raised p-3">
          <p className="truncate text-sm font-bold">{user?.username}</p>
          <p className="truncate text-xs capitalize text-muted">{user?.role}{user?.district && ` · ${user.district}`}</p>
          <button type="button" onClick={out} className="mt-2 flex items-center gap-2 text-[13px] font-semibold text-muted hover:text-danger"><LogOut size={15} />Sign out</button>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-[1000] px-3 pt-3">
          <div className="rounded-[30px] border border-line bg-surface/90 shadow-soft backdrop-blur-xl">
          <div className="flex h-16 items-center gap-3 px-4 lg:px-6">
            <div className="lg:hidden"><Logo compact sub={sub} /></div>
            <div className="min-w-0 flex-1">{status}</div>
            <SoundToggle /><NoticeBell /><ThemeToggle />
            <button type="button" onClick={out} aria-label="Sign out" className="grid size-10 shrink-0 place-items-center rounded-full border border-line bg-surface text-muted hover:text-danger lg:hidden"><LogOut size={18} /></button>
          </div>
          <nav aria-label="Sections" className="flex gap-1 overflow-x-auto px-3 pb-2 no-bar lg:hidden">{nav.map(item => link(item, false))}</nav>
          </div>
        </header>
        <main className="p-3 pt-4 lg:p-4 lg:pt-4">
          {children ?? (
            <AnimatePresence mode="wait" initial={false}><Page key={key}>{outlet}</Page></AnimatePresence>
          )}
          <p className="mt-8 text-center text-xs text-muted">Student prototype, not an official system · Ambulances and hospital replies are simulated</p>
        </main>
      </div>
    </div>
  );
}
