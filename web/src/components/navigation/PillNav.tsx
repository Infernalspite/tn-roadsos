/* The dark pill across the top: home, named sections with a line under each, search, language and theme. */
import { motion } from "framer-motion";
import { Home, Search } from "lucide-react";
import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { useUi } from "../../context/store";
import { useT } from "../../hooks";
import { LangToggle, ThemeToggle } from "../common/controls";
import { cx } from "../common/ui";

export interface Section { to: string; label: string; sub: string; end?: boolean }

const round = "grid size-10 shrink-0 place-items-center rounded-full border border-line transition-colors hover:border-accent hover:bg-raised";

export function PillNav({ sections, homeTo = "/", children }: { sections: Section[]; homeTo?: string; children?: ReactNode }) {
  const t = useT();
  const search = useUi(s => s.setSearch);
  return (
    <header className="sticky top-0 z-[1000] px-3 pt-3">
      <motion.div initial={{ y: -40, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ type: "spring", stiffness: 260, damping: 26 }}
        className="panel mx-auto flex h-16 max-w-6xl items-center gap-2 rounded-full px-3 shadow-float">
        <Link to={homeTo} aria-label="TN RoadSOS home" className={cx(round, "text-accent")}><Home size={19} /></Link>
        {!children && <Link to={homeTo} className="whitespace-nowrap font-display text-[15px] font-extrabold tracking-tight lg:hidden xl:block">TN RoadSOS</Link>}
        {children}
        <nav aria-label="Main" className="mx-auto hidden items-center gap-0.5 lg:flex">
          {sections.map(s => (
            <NavLink key={s.to} to={s.to} end={s.end} className={({ isActive }) => cx("relative rounded-full px-3 py-1.5 leading-tight transition-colors", !isActive && "hover:bg-raised")}>
              {({ isActive }) => <>
                {isActive && <motion.span layoutId="pill-nav" className="absolute inset-0 rounded-full bg-raised" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
                <span className="relative block whitespace-nowrap text-[13px] font-bold">{s.label}</span>
                <span className="relative block whitespace-nowrap text-[11px] text-muted">{s.sub}</span>
              </>}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex shrink-0 items-center gap-1.5 lg:ml-0">
          <button type="button" onClick={() => search(true)} aria-label={t("search")} title={`${t("search")} (Ctrl+K)`} className={round}><Search size={19} /></button>
          <LangToggle /><ThemeToggle />
        </div>
      </motion.div>
    </header>
  );
}
