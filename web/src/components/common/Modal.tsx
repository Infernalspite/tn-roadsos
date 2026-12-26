/* A dialog on large screens, a bottom sheet on phones. Traps focus and closes on Escape. */
import { AnimatePresence, motion } from "framer-motion";
import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { cx } from "./ui";

export function Modal({ open, onClose, title, children, wide, bare }:
  { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean; bare?: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!open) return;
    const before = document.activeElement as HTMLElement | null;
    document.body.style.overflow = "hidden";
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") return close.current();
      if (e.key !== "Tab" || !box.current) return;
      const items = [...box.current.querySelectorAll<HTMLElement>('a[href],button:not([disabled]),input,select,textarea,[tabindex="0"]')];
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", key);
    if (!box.current?.contains(document.activeElement)) box.current?.focus();
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = ""; before?.focus?.(); };
  }, [open]);

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-[1200] flex items-end justify-center sm:items-center sm:p-6"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
          <div className="absolute inset-0 bg-[#0b151e]/55 backdrop-blur-sm" onClick={onClose} />
          <motion.div ref={box} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
            initial={{ y: 60, scale: 0.97 }} animate={{ y: 0, scale: 1 }} exit={{ y: 40, opacity: 0 }}
            transition={{ type: "spring", stiffness: 420, damping: 36 }}
            className={cx("relative max-h-[94dvh] w-full overflow-y-auto rounded-t-[28px] border border-line bg-surface shadow-float focus:outline-none sm:rounded-[28px]",
              wide ? "sm:max-w-2xl" : "sm:max-w-md")}>
            {!bare && (
              <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-surface/95 px-5 py-3.5 backdrop-blur">
                <h2 className="text-base font-bold">{title}</h2>
                <button type="button" onClick={onClose} aria-label="Close" className="grid size-9 place-items-center rounded-full text-muted hover:bg-raised hover:text-ink">
                  <X size={18} />
                </button>
              </div>
            )}
            <div className={bare ? "" : "p-5"}>{children}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
