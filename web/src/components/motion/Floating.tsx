/* A card that bobs gently and can be picked up and thrown around inside its frame.
   A drag never counts as a click, so links and call buttons on it stay safe. */
import { motion, useReducedMotion } from "framer-motion";
import { useRef, type ReactNode, type RefObject } from "react";
import { cx } from "../common/ui";

export function Floating({ frame, children, className, delay = 0, tilt = 0 }:
  { frame: RefObject<HTMLElement | null>; children: ReactNode; className?: string; delay?: number; tilt?: number }) {
  const dragged = useRef(false);
  const reduce = useReducedMotion();
  return (
    <motion.div drag dragConstraints={frame} dragElastic={0.12} dragMomentum dragTransition={{ power: 0.15, timeConstant: 160 }}
      onPointerDown={() => { dragged.current = false; }} onDragStart={() => { dragged.current = true; }}
      onClickCapture={e => { if (dragged.current) { e.preventDefault(); e.stopPropagation(); } }}
      initial={{ opacity: 0, scale: 0.85, rotate: 0 }} animate={{ opacity: 1, scale: 1, rotate: tilt }}
      transition={{ type: "spring", stiffness: 260, damping: 22, delay }}
      whileHover={{ scale: 1.03 }} whileDrag={{ scale: 1.07, rotate: 0, zIndex: 30 }}
      className={cx("cursor-grab touch-none select-none active:cursor-grabbing", className)}>
      <motion.div animate={reduce ? undefined : { y: [0, -7, 0] }} transition={{ duration: 4.2, repeat: Infinity, ease: "easeInOut", delay }}>
        {children}
      </motion.div>
    </motion.div>
  );
}
