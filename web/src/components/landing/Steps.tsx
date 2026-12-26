/* How it works, one step at a time: the bars fill and move on; tap a bar or swipe the card to choose. */
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Building2, ChevronLeft, ChevronRight, Hospital, MapPin, Siren } from "lucide-react";
import { useEffect, useState } from "react";
import { useT } from "../../hooks";
import { cx } from "../common/ui";

const ICONS = [Siren, MapPin, Hospital, Building2];
const SECONDS = 5;

export function Steps() {
  const t = useT();
  const reduce = useReducedMotion();
  const [at, setAt] = useState(0);
  const [held, setHeld] = useState(false);
  const moving = !reduce && !held;
  const go = (next: number) => setAt((next + ICONS.length) % ICONS.length);

  useEffect(() => {
    if (!moving) return;
    const timer = setTimeout(() => go(at + 1), SECONDS * 1000);
    return () => clearTimeout(timer);
  }, [at, moving]);

  const Icon = ICONS[at], n = at + 1;
  return (
    <section onMouseEnter={() => setHeld(true)} onMouseLeave={() => setHeld(false)} onFocus={() => setHeld(true)} onBlur={() => setHeld(false)}
      className="flex h-full flex-col rounded-[28px] border border-line bg-surface p-5 shadow-soft sm:p-7" aria-roledescription="carousel" aria-label={t("how_title")}>
      <h2 className="text-xl font-extrabold">{t("how_title")}</h2>
      <div className="mt-4 grid grid-cols-4 gap-2">
        {ICONS.map((_, i) => (
          <button key={i} type="button" onClick={() => go(i)} aria-label={t("how_" + (i + 1))} aria-current={i === at} className="group py-2">
            <span className="block h-1.5 overflow-hidden rounded-full bg-raised group-hover:bg-line">
              <motion.span key={i === at ? "on" + at + moving : "off"} className="block h-full origin-left rounded-full bg-accent"
                initial={{ scaleX: i < at ? 1 : i === at && moving ? 0 : i === at ? 1 : 0 }} animate={{ scaleX: i <= at ? 1 : 0 }}
                transition={{ duration: i === at && moving ? SECONDS : 0, ease: "linear" }} />
            </span>
          </button>
        ))}
      </div>
      <motion.div drag="x" dragConstraints={{ left: 0, right: 0 }} dragElastic={0.25}
        onDragEnd={(_, info) => { if (Math.abs(info.offset.x) > 50) go(at + (info.offset.x < 0 ? 1 : -1)); }}
        className="mt-3 flex-1 cursor-grab touch-pan-y rounded-[24px] bg-hl p-5 active:cursor-grabbing">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={at} initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -30 }} transition={{ duration: 0.22 }} className="flex items-start gap-4">
            <motion.span initial={{ rotate: -20, scale: 0.7 }} animate={{ rotate: 0, scale: 1 }} transition={{ type: "spring", stiffness: 300, damping: 16 }}
              className={cx("grid size-16 shrink-0 place-items-center rounded-[20px]", at === 0 ? "bg-danger text-white" : "bg-accent text-accent-ink")}>
              <Icon size={30} />
            </motion.span>
            <div className="min-h-24">
              <h3 className="text-lg font-bold">{n}. {t("how_" + n)}</h3>
              <p className="mt-1 text-sm">{t("how_" + n + "b")}</p>
            </div>
          </motion.div>
        </AnimatePresence>
      </motion.div>
      <div className="mt-3 flex justify-end gap-2">
        <button type="button" onClick={() => go(at - 1)} aria-label={t("back")} className="grid size-10 place-items-center rounded-full bg-raised hover:bg-line"><ChevronLeft size={18} /></button>
        <button type="button" onClick={() => go(at + 1)} aria-label={`${t("how_title")} →`} className="grid size-10 place-items-center rounded-full bg-raised hover:bg-line"><ChevronRight size={18} /></button>
      </div>
    </section>
  );
}
