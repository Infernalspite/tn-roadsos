/* Brand mark, theme, language, sound and the notification bell. */
import { AnimatePresence, motion } from "framer-motion";
import { Bell, Moon, Sun, Volume2, VolumeX } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useNotices, usePrefs, chime } from "../../context/store";
import { useTheme } from "../../context/ThemeProvider";
import { useT } from "../../hooks";
import { ago, TONE_VAR } from "../../utils/format";
import { cx } from "./ui";

export function Logo({ to = "/", sub, compact }: { to?: string; sub?: string; compact?: boolean }) {
  return (
    <Link to={to} className="flex items-center gap-2.5" aria-label="TN RoadSOS home">
      <img src="/icon.svg" alt="" className="size-9" />
      <span className={cx("leading-tight", compact && "max-sm:hidden")}>
        <span className="block font-display text-[15px] font-extrabold tracking-tight">TN RoadSOS</span>
        {sub && <span className="block text-[11px] font-medium text-muted">{sub}</span>}
      </span>
    </Link>
  );
}

const round = "grid size-10 shrink-0 place-items-center rounded-full border border-line bg-surface text-muted transition-colors hover:text-ink hover:border-accent";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const t = useT();
  return (
    <motion.button type="button" whileTap={{ scale: 0.9 }} className={round} aria-label={t("theme")} title={t("theme")} aria-pressed={theme === "dark"}
      onClick={e => { const r = e.currentTarget.getBoundingClientRect(); toggle({ x: r.x + r.width / 2, y: r.y + r.height / 2 }); }}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={theme} initial={{ rotate: -90, scale: 0.4, opacity: 0 }} animate={{ rotate: 0, scale: 1, opacity: 1 }}
          exit={{ rotate: 90, scale: 0.4, opacity: 0 }} transition={{ duration: 0.18 }}>
          {theme === "dark" ? <Moon size={18} /> : <Sun size={18} />}
        </motion.span>
      </AnimatePresence>
    </motion.button>
  );
}

export function LangToggle() {
  const lang = usePrefs(s => s.lang), set = usePrefs(s => s.set);
  return (
    <motion.button type="button" whileTap={{ scale: 0.95 }} onClick={() => set({ lang: lang === "en" ? "ta" : "en" })}
      className="h-10 shrink-0 rounded-full border border-line bg-surface px-3.5 text-[13px] font-semibold hover:border-accent"
      aria-label={lang === "en" ? "தமிழுக்கு மாற்று" : "Switch to English"}>
      {lang === "en" ? "தமிழ்" : "English"}
    </motion.button>
  );
}

export function SoundToggle() {
  const sound = usePrefs(s => s.sound), set = usePrefs(s => s.set);
  return (
    <button type="button" className={round} aria-pressed={sound} aria-label={sound ? "Mute alert sound" : "Turn on alert sound"}
      title={sound ? "Alert sound on" : "Alert sound off"} onClick={() => { set({ sound: !sound }); if (!sound) chime(); }}>
      {sound ? <Volume2 size={18} /> : <VolumeX size={18} />}
    </button>
  );
}

export function NoticeBell() {
  const { history, unread, read, clear } = useNotices();
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <button type="button" className={round} aria-label={`Notifications${unread ? `, ${unread} new` : ""}`} aria-expanded={open}
        onClick={() => { setOpen(!open); read(); }}>
        <Bell size={18} />
      </button>
      {unread > 0 && <span className="pointer-events-none absolute -right-0.5 -top-0.5 grid min-w-5 place-items-center rounded-full bg-danger px-1 text-[11px] font-bold text-white">{unread}</span>}
      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-[900]" onClick={() => setOpen(false)} />
            <motion.div initial={{ opacity: 0, y: -8, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: 0.97 }}
              className="absolute right-0 top-12 z-[901] max-h-[70vh] w-80 max-w-[85vw] overflow-y-auto rounded-2xl border border-line bg-surface p-2 shadow-float">
              <div className="flex items-center justify-between px-2 py-1">
                <p className="text-sm font-bold">Notifications</p>
                {history.length > 0 && <button type="button" onClick={clear} className="text-xs font-semibold text-accent">Clear</button>}
              </div>
              {history.length === 0 && <p className="px-2 py-6 text-center text-sm text-muted">Nothing yet. New accidents and hospital answers show here.</p>}
              {history.map(n => (
                <Link key={n.id} to={n.to ?? "#"} onClick={() => setOpen(false)} className="flex gap-2.5 rounded-xl px-2 py-2.5 hover:bg-raised">
                  <span className="mt-1.5 size-2 shrink-0 rounded-full" style={{ background: TONE_VAR[n.tone === "info" ? "accent" : n.tone] }} />
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold">{n.title}</span>
                    {n.body && <span className="block truncate text-xs text-muted">{n.body}</span>}
                    <span className="block text-[11px] text-muted">{ago(n.at)}</span>
                  </span>
                </Link>
              ))}
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
