/* Slide-in notices. Urgent ones stay until dismissed; the rest leave on their own. */
import { AnimatePresence, motion } from "framer-motion";
import { CircleAlert, CircleCheck, Info, TriangleAlert, X } from "lucide-react";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useNotices, type Notice } from "../../context/store";
import { TONE_VAR } from "../../utils/format";

const ICON = { info: Info, good: CircleCheck, warn: TriangleAlert, danger: CircleAlert };

function Toast({ notice }: { notice: Notice }) {
  const dismiss = useNotices(s => s.dismiss);
  const go = useNavigate();
  useEffect(() => {
    if (notice.tone === "danger") return;
    const timer = setTimeout(() => dismiss(notice.id), 6000);
    return () => clearTimeout(timer);
  }, [notice, dismiss]);
  const Icon = ICON[notice.tone];
  const tone = TONE_VAR[notice.tone === "info" ? "accent" : notice.tone];
  return (
    <motion.div layout initial={{ opacity: 0, x: 60 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 80 }}
      drag="x" dragConstraints={{ left: 0, right: 0 }} onDragEnd={(_, i) => { if (Math.abs(i.offset.x) > 90) dismiss(notice.id); }}
      transition={{ type: "spring", stiffness: 420, damping: 34 }}
      role={notice.tone === "danger" ? "alert" : "status"}
      className="pointer-events-auto flex w-[22rem] max-w-[calc(100vw-1.5rem)] items-start gap-3 rounded-2xl border border-line bg-surface p-3.5 shadow-float"
      style={{ borderLeft: `4px solid ${tone}` }}>
      <Icon size={20} style={{ color: tone }} className="mt-0.5 shrink-0" />
      <button type="button" className="min-w-0 flex-1 text-left" onClick={() => { if (notice.to) go(notice.to); dismiss(notice.id); }}>
        <span className="block text-sm font-bold">{notice.title}</span>
        {notice.body && <span className="block text-[13px] text-muted">{notice.body}</span>}
      </button>
      <button type="button" aria-label="Dismiss" onClick={() => dismiss(notice.id)} className="text-muted hover:text-ink"><X size={16} /></button>
    </motion.div>
  );
}

export function Toaster() {
  const toasts = useNotices(s => s.toasts);
  return (
    <div className="pointer-events-none fixed right-3 top-20 z-[1300] flex flex-col items-end gap-2">
      <AnimatePresence>{toasts.map(n => <Toast key={n.id} notice={n} />)}</AnimatePresence>
    </div>
  );
}
