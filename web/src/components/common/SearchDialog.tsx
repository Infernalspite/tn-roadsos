/* Search behind the magnifier (or Ctrl+K): a screen, or a hospital, police station and so on by name or town. */
import { ArrowRight, Navigation, Phone, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useT } from "../../hooks";
import { dial, directions, km, usable } from "../../utils/geo";
import { Modal } from "./Modal";
import { Input } from "./ui";

export function SearchDialog() {
  const t = useT();
  const open = useUi(s => s.search), setOpen = useUi(s => s.setSearch);
  const places = useReference(s => s.places);
  const spot = usePrefs(s => s.spot), lang = usePrefs(s => s.lang);
  const go = useNavigate();
  const [text, setText] = useState("");
  const box = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen(true); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [setOpen]);
  useEffect(() => {
    if (!open) return;
    setText("");
    const frame = requestAnimationFrame(() => box.current?.focus());
    return () => cancelAnimationFrame(frame);
  }, [open]);

  const screens: [string, string][] = [["/app", t("home")], ["/app/nearby", t("nearby")], ["/app/report", t("report")],
    ["/app/assistant", t("assistant")], ["/app/reports", t("my_reports")], ["/app/help", t("help")], ["/app/quiz", t("quiz")], ["/app/cameras", t("cameras_title")], ["/login", t("sign_in")]];
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = (hay: string) => words.every(w => hay.toLowerCase().includes(w));
  const pages = screens.filter(([, label]) => matches(label));

  const found = useMemo(() => {
    const asked = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!asked.length) return [];
    return places.filter(usable)
      .filter(p => { const hay = [p.name, p.ta, p.address, p.district, p.kind].filter(Boolean).join(" ").toLowerCase(); return asked.every(w => hay.includes(w)); })
      .map(p => ({ place: p, away: spot ? km(spot, p) : null }))
      .sort((a, b) => (a.away ?? 0) - (b.away ?? 0) || (a.place.name || "").localeCompare(b.place.name || ""))
      .slice(0, 12);
  }, [places, text, spot]);

  const open_ = (to: string) => { setOpen(false); go(to); };

  return (
    <Modal open={open} onClose={() => setOpen(false)} title={t("search")} wide>
      <div className="relative">
        <Search size={18} aria-hidden className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
        <Input ref={box} value={text} onChange={e => setText(e.target.value)} placeholder={t("search_hint")} aria-label={t("search_hint")} className="!pl-11" />
      </div>
      {pages.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2">
          {pages.map(([to, label]) => (
            <li key={to}><button type="button" onClick={() => open_(to)} className="inline-flex h-9 items-center gap-1.5 rounded-full bg-raised px-3.5 text-[13px] font-semibold hover:bg-line">{label}<ArrowRight size={14} /></button></li>
          ))}
        </ul>
      )}
      <ul className="mt-3 space-y-2" aria-live="polite">
        {found.map(({ place, away }) => (
          <li key={place.id} className="flex items-center gap-3 rounded-2xl border border-line p-3">
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold">{(lang === "ta" && place.ta) || place.name || t("one_" + place.kind)}</p>
              <p className="truncate text-[13px] text-muted">{[t("one_" + place.kind), place.district, away === null ? "" : t("km", { n: away.toFixed(1) })].filter(Boolean).join(" · ")}</p>
            </div>
            {place.phone && <a href={dial(place.phone)} aria-label={`${t("call")}: ${place.name}`} className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-accent-ink"><Phone size={16} /></a>}
            <a href={directions(place)} target="_blank" rel="noreferrer" aria-label={`${t("directions")}: ${place.name}`} className="grid size-10 shrink-0 place-items-center rounded-full bg-raised hover:bg-line"><Navigation size={16} /></a>
          </li>
        ))}
      </ul>
      {words.length > 0 && !found.length && !pages.length && <p className="mt-4 text-center text-sm text-muted">{t("search_none")}</p>}
    </Modal>
  );
}
