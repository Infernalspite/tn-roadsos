/* The real outline of Tamil Nadu (from the OpenStreetMap data in this repository) with a quiet
   network of routes and pulses over it. Decoration only. */
import { motion, useReducedMotion } from "framer-motion";
import { useMemo } from "react";
import { useReference } from "../../context/reference";
import { cx } from "./ui";

const CITIES: Record<string, [number, number]> = {
  Chennai: [80.27, 13.08], Coimbatore: [76.96, 11.02], Madurai: [78.12, 9.93], Trichy: [78.69, 10.79],
  Salem: [78.15, 11.66], Tirunelveli: [77.7, 8.73], Vellore: [79.13, 12.92], Thanjavur: [79.14, 10.79],
};
const ROUTES = [["Chennai", "Vellore", "Salem", "Coimbatore"], ["Chennai", "Trichy", "Madurai", "Tirunelveli"],
  ["Salem", "Trichy", "Thanjavur"], ["Coimbatore", "Madurai"]];
const SCALE = 100, COS = Math.cos((10.9 * Math.PI) / 180);
const project = ([lon, lat]: [number, number]) => [(lon - 76.1) * COS * SCALE, (13.7 - lat) * SCALE] as const;
const path = (points: [number, number][], step = 1) =>
  points.filter((_, i) => i % step === 0 || i === points.length - 1).map((p, i) => (i ? "L" : "M") + project(p).map(n => n.toFixed(1)).join(" ")).join("");

export function NetworkBackground({ className }: { className?: string }) {
  const outline = useReference(s => s.map?.outline);
  const shapes = useMemo(() => (outline ?? []).map(ring => path(ring, 3) + "Z"), [outline]);
  const reduce = useReducedMotion();
  const width = (80.5 - 76.1) * COS * SCALE, height = (13.7 - 7.9) * SCALE;
  return (
    <svg viewBox={`-20 -20 ${width + 40} ${height + 40}`} className={cx("pointer-events-none select-none", className)} aria-hidden>
      {shapes.map((d, i) => (
        <motion.path key={i} d={d} fill="color-mix(in srgb, var(--accent) 5%, transparent)" stroke="color-mix(in srgb, var(--accent) 45%, transparent)" strokeWidth={1}
          initial={reduce ? false : { pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }} transition={{ duration: 2, ease: "easeInOut" }} />
      ))}
      {ROUTES.map((route, i) => (
        <path key={i} d={path(route.map(c => CITIES[c]))} fill="none" stroke="var(--cyan)" strokeOpacity={0.55} strokeWidth={1.4} className="route-dash" />
      ))}
      {Object.entries(CITIES).map(([name, at], i) => {
        const [x, y] = project(at);
        return (
          <g key={name}>
            {!reduce && (
              <motion.circle cx={x} cy={y} fill="none" stroke={i % 3 ? "var(--accent)" : "var(--danger)"} strokeWidth={1.2}
                initial={{ r: 3, opacity: 0.8 }} animate={{ r: 22, opacity: 0 }} transition={{ duration: 2.8, repeat: Infinity, delay: i * 0.45, ease: "easeOut" }} />
            )}
            <circle cx={x} cy={y} r={3.2} fill={i % 3 ? "var(--accent)" : "var(--danger)"} />
          </g>
        );
      })}
    </svg>
  );
}
