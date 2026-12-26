/* Tiles a person can put in their own order. Dragging is on only after "Arrange" is pressed,
   so a swipe over the tiles still scrolls the page and a tap still opens them. */
import { motion, useReducedMotion, type PanInfo } from "framer-motion";
import { Check, GripVertical, Move } from "lucide-react";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { usePrefs } from "../../context/store";
import { useT } from "../../hooks";
import { cx } from "../common/ui";

export interface Tile { id: string; node: ReactNode }

/* The saved order, with tiles it has never seen added at the end. */
const sorted = (tiles: Tile[], saved: string[] = []) => {
  const place = (id: string) => { const i = saved.indexOf(id); return i < 0 ? saved.length + 1 : i; };
  return [...tiles].sort((a, b) => place(a.id) - place(b.id));
};

export function useArrange(name: string) {
  const [on, setOn] = useState(false);
  const saved = usePrefs(s => s.order[name]);
  const set = usePrefs(s => s.set);
  const save = (ids: string[]) => set({ order: { ...usePrefs.getState().order, [name]: ids } });
  return { on, setOn, saved, save };
}
export type Arrangement = ReturnType<typeof useArrange>;

export function ArrangeButton({ state }: { state: Arrangement }) {
  const t = useT();
  return (
    <div className="flex items-center gap-2">
      {state.on && !!state.saved?.length && (
        <button type="button" onClick={() => state.save([])} className="text-[13px] font-semibold text-muted hover:text-ink">{t("reset")}</button>
      )}
      <button type="button" aria-pressed={state.on} onClick={() => state.setOn(!state.on)}
        className={cx("inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-[13px] font-semibold transition-colors",
          state.on ? "bg-accent text-accent-ink" : "bg-raised text-ink hover:bg-line")}>
        {state.on ? <Check size={14} /> : <Move size={14} />}{state.on ? t("arrange_done") : t("arrange")}
      </button>
    </div>
  );
}

export function ArrangeGrid({ tiles, state, className }: { tiles: Tile[]; state: Arrangement; className?: string }) {
  const t = useT();
  const reduce = useReducedMotion();
  const boxes = useRef(new Map<string, HTMLDivElement>());
  const list = sorted(tiles, state.saved);

  const move = (id: string, to: number) => {
    const ids = list.map(x => x.id), from = ids.indexOf(id);
    if (to < 0 || to >= ids.length || to === from) return;
    ids.splice(to, 0, ids.splice(from, 1)[0]);
    state.save(ids);
  };

  const drag = (id: string, info: PanInfo) => {
    const x = info.point.x - window.scrollX, y = info.point.y - window.scrollY;
    const over = list.findIndex(tile => {
      if (tile.id === id) return false;
      const r = boxes.current.get(tile.id)?.getBoundingClientRect();
      // The inner part of a tile, so two neighbours do not swap back and forth on their shared edge.
      return !!r && x > r.left + r.width * 0.2 && x < r.right - r.width * 0.2 && y > r.top + r.height * 0.2 && y < r.bottom - r.height * 0.2;
    });
    if (over >= 0) move(id, over);
  };

  const keys = (e: KeyboardEvent, id: string, at: number) => {
    const step = e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : 0;
    if (!step) return;
    e.preventDefault();
    move(id, at + step);
  };

  return (
    <>
      {state.on && <p className="mb-2 text-[13px] text-muted">{t("arrange_hint")}</p>}
      <div className={className}>
        {list.map((tile, at) => (
          <motion.div key={tile.id} layout ref={el => { if (el) boxes.current.set(tile.id, el); else boxes.current.delete(tile.id); }}
            drag={state.on} dragSnapToOrigin dragElastic={1} dragMomentum={false} onDrag={(_, info) => drag(tile.id, info)}
            whileDrag={{ scale: 1.08, zIndex: 30, boxShadow: "var(--shadow-lg)" }}
            transition={{ type: "spring", stiffness: 500, damping: 38 }}
            tabIndex={state.on ? 0 : undefined} onKeyDown={state.on ? e => keys(e, tile.id, at) : undefined} data-tile={tile.id}
            className={cx("relative rounded-[24px]", state.on && "cursor-grab touch-none select-none active:cursor-grabbing")}>
            <motion.div className={cx("h-full", state.on && "pointer-events-none")} inert={state.on}
              animate={state.on && !reduce ? { rotate: at % 2 ? [1.1, -1.1, 1.1] : [-1.1, 1.1, -1.1] } : { rotate: 0 }}
              transition={state.on ? { duration: 0.32, repeat: Infinity, ease: "easeInOut" } : { duration: 0.15 }}>
              {tile.node}
            </motion.div>
            {state.on && <GripVertical size={15} aria-hidden className="pointer-events-none absolute right-1.5 top-1.5 text-muted" />}
          </motion.div>
        ))}
      </div>
    </>
  );
}
