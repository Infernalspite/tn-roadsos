/* Small pieces used across the citizen screens. */
import { motion, useReducedMotion } from "framer-motion";
import { BadgeCheck, Navigation, Phone, Siren } from "lucide-react";
import { useReference } from "../../context/reference";
import { useT } from "../../hooks";
import type { Place } from "../../services/types";
import { dial, directions, driveMinutes } from "../../utils/geo";
import { usePrefs } from "../../context/store";
import { Badge, buttonClass, cx } from "../common/ui";

export function CallButtons({ className, size = "lg" }: { className?: string; size?: "md" | "lg" }) {
  const t = useT();
  return (
    <div className={cx("grid grid-cols-2 gap-2.5", className)}>
      <a href="tel:108" className={cx(buttonClass("outline-danger", size, true), "whitespace-nowrap !px-3")}><Phone size={18} />{t("call_108")}</a>
      <a href="tel:112" className={cx(buttonClass("outline-danger", size, true), "whitespace-nowrap !px-3")}><Phone size={18} />{t("call_112")}</a>
    </div>
  );
}

export function SosButton({ onPress, size = 208 }: { onPress: () => void; size?: number }) {
  const t = useT();
  const reduce = useReducedMotion();
  return (
    <div className="relative grid place-items-center" style={{ width: size * 1.35, height: size * 1.35 }}>
      {!reduce && [0, 0.8, 1.6].map(delay => (
        <span key={delay} aria-hidden className="sos-ring absolute rounded-full bg-danger/30" style={{ width: size, height: size, animationDelay: delay + "s" }} />
      ))}
      <motion.button type="button" onClick={onPress} aria-label={t("sos_hint")} whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.93 }}
        className="relative grid place-items-center rounded-full text-white shadow-[0_22px_60px_-12px_rgba(220,27,48,0.65)]"
        style={{ width: size, height: size, background: "radial-gradient(circle at 32% 26%, #ff6b78, #dc1b30 52%, #a80d22)" }}>
        <span className="flex flex-col items-center">
          <Siren size={size * 0.17} strokeWidth={2.4} aria-hidden />
          <span className="mt-1 font-display font-extrabold leading-none" style={{ fontSize: size * 0.24 }}>{t("sos")}</span>
          <span className="mt-2 max-w-[78%] text-center text-[13px] font-semibold leading-snug opacity-95">{t("sos_hint")}</span>
        </span>
      </motion.button>
    </div>
  );
}

const CAPS = ["emergency", "ct", "neuro", "ortho", "surgeon"];

/* What a phone check was told. Lines left unknown are not mentioned. */
export function CapLines({ id }: { id: string }) {
  const t = useT();
  const check = useReference(s => s.checked[id]);
  if (!check) return null;
  const list = (answer: string) => CAPS.flatMap(cap => {
    const when = ["day", "night"].filter(p => check.caps?.[`${cap}_${p}`] === answer);
    return when.length ? [t("cap_" + cap) + (when.length === 1 ? ` (${t("at_" + when[0])})` : "")] : [];
  });
  const has = list("yes"), not = list("no");
  return (
    <div className="mt-1 text-[13px]">
      {has.length > 0 && <p><span className="text-ok">●</span> {t("has", { list: has.join(", ") })}</p>}
      {not.length > 0 && <p className="text-muted"><span className="text-danger">●</span> {t("has_not", { list: not.join(", ") })}</p>}
    </div>
  );
}

export function PlaceRow({ place, onPick, picked }: { place: Place & { km: number }; onPick?: () => void; picked?: boolean }) {
  const t = useT();
  const lang = usePrefs(s => s.lang);
  const check = useReference(s => s.checked[place.id]);
  const name = (lang === "ta" && place.ta) || place.name || t("one_" + place.kind);
  return (
    <motion.li layout="position" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      className={cx("rounded-2xl border bg-surface p-4 transition-colors", picked ? "border-accent ring-4 ring-accent/10" : "border-line")}>
      <button type="button" onClick={onPick} className="flex w-full items-start justify-between gap-3 text-left" disabled={!onPick}>
        <span className="min-w-0">
          <span className="block font-semibold leading-snug">{name}</span>
          <span className="block text-[13px] text-muted">{[place.address, place.district].filter(Boolean).join(", ")}</span>
        </span>
        <span className="shrink-0 text-right">
          <span className="block font-display text-lg font-extrabold leading-tight tabular-nums">{place.km.toFixed(1)}<span className="text-xs font-semibold text-muted"> km</span></span>
          <span className="block text-xs text-muted">{t("about_minutes", { n: driveMinutes(place.km) })}</span>
        </span>
      </button>
      {(place.flags.some(f => ["major", "emergency", "govt"].includes(f)) || check) && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {check && <Badge tone="good"><BadgeCheck size={13} />{t("checked_on", { date: check.on })}</Badge>}
          {place.flags.filter(f => ["major", "emergency", "govt"].includes(f)).map(f => (
            <Badge key={f} tone={f === "major" ? "accent" : "muted"}>{t(f === "emergency" ? "emergency_tag" : f)}</Badge>
          ))}
        </div>
      )}
      <CapLines id={place.id} />
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {place.phone
          ? <a href={dial(place.phone)} className={buttonClass("primary", "sm")}><Phone size={15} />{t("call")} {place.phone}</a>
          : <span className="mr-1 text-[13px] text-muted">{t("no_phone")}</span>}
        <a href={directions(place)} target="_blank" rel="noreferrer" className={buttonClass("outline", "sm")}><Navigation size={15} />{t("directions")}</a>
      </div>
    </motion.li>
  );
}
