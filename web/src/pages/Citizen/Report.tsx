/* Report without a long form: the location is enough; voice or typing fills in the rest. */
import { motion } from "framer-motion";
import { MapPin, Mic, Send, Sparkle, Square } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Badge, Button, Card, cx, Label, Segmented } from "../../components/common/ui";
import { CallButtons } from "../../components/emergency/parts";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { useSpeech } from "../../hooks/speech";
import { publicApi } from "../../services/api";
import { sendReport } from "../../services/reporting";
import type { Understood } from "../../services/types";

export default function Report() {
  const t = useT();
  useTitle(t("report_title"));
  const lang = usePrefs(s => s.lang), spot = usePrefs(s => s.spot), set = usePrefs(s => s.set);
  const pickPlace = useUi(s => s.setPlacePicker);
  const go = useNavigate();
  const [params] = useSearchParams();
  const [text, setText] = useState("");
  const [voiceLang, setVoiceLang] = useState<"ta-IN" | "en-IN">(lang === "ta" ? "ta-IN" : "en-IN");
  const [heard, setHeard] = useState<Understood | null>(null);
  const [hurt, setHurt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const speech = useSpeech(words => { setText(words); setHeard(null); });

  useEffect(() => { if (params.get("voice") && speech.supported) speech.start(voiceLang); }, []);

  const read = async () => {
    if (!text.trim()) return;
    setProblem("");
    try {
      const found = await publicApi.understand(text.slice(0, 500), spot ?? undefined);
      setHeard(found);
      if (found.injured) setHurt(Math.min(found.injured, 4));
      if (found.place) set({ spot: { lat: found.place.lat, lon: found.place.lon, name: (lang === "ta" && found.place.ta) || found.place.name, source: "town" } });
    } catch (e) { setProblem((e as Error).message); }
  };

  const send = async () => {
    if (!spot) return pickPlace(true);
    setBusy(true); setProblem("");
    const result = await sendReport(spot, {
      ...(text.trim() ? { note: text.trim().slice(0, 300) } : {}), ...(hurt ? { injured: hurt } : {}),
      ...(heard?.vehicles.length ? { vehicles: heard.vehicles.join(", ") } : {}),
    });
    setBusy(false);
    if (result.kind === "sent") go("/app/reports/" + result.id);
    else setProblem(result.kind === "queued" ? t("send_failed") : result.message);
  };

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold">{t("report_title")}</h1>
        <p className="text-muted">{t("report_sub")}</p>
      </div>
      <CallButtons size="md" />

      <button type="button" onClick={() => pickPlace(true)} className={cx("flex w-full items-center gap-3 rounded-[20px] border bg-surface p-4 text-left", spot ? "border-line" : "border-danger")}>
        <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-danger/10 text-danger"><MapPin size={21} /></span>
        <span className="min-w-0">
          <span className="block font-semibold">{spot ? (spot.name ? t("near", { name: spot.name }) : t("your_location")) : t("where_first")}</span>
          {spot && <span className="text-xs tabular-nums text-muted">{spot.lat.toFixed(5)}, {spot.lon.toFixed(5)}</span>}
        </span>
        <span className="ml-auto shrink-0 text-sm font-semibold text-accent">{spot ? t("change_place") : t("set_location")}</span>
      </button>

      <Card className="space-y-4 p-5">
        <Label text={t("describe")}>
          <textarea value={text} onChange={e => { setText(e.target.value); setHeard(null); }} rows={3} maxLength={500} placeholder={t("describe_hint")}
            className="w-full resize-none rounded-2xl border border-line bg-surface p-4 text-[15px] focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15" />
        </Label>
        {speech.supported && (
          <div className="flex flex-wrap items-center gap-2.5">
            <Button variant={speech.listening ? "danger" : "dark"} icon={speech.listening ? <Square size={16} /> : <Mic size={17} />}
              onClick={() => (speech.listening ? speech.stop() : speech.start(voiceLang))}>
              {speech.listening ? t("stop") : t("speak")}
            </Button>
            <Segmented id="voice" label={t("speak_lang")} value={voiceLang} onChange={setVoiceLang} options={[["ta-IN", "தமிழ்"], ["en-IN", "English"]]} />
            {speech.listening && (
              <span className="flex h-5 items-center gap-0.5" aria-label={t("listening")}>
                {[0, 1, 2, 3, 4].map(i => <motion.span key={i} className="w-1 rounded-full bg-danger" animate={{ height: [6, 18, 6] }} transition={{ duration: 0.7, repeat: Infinity, delay: i * 0.1 }} />)}
              </span>
            )}
            <p className="w-full text-xs text-muted">{t("mic_note")}</p>
          </div>
        )}
        {speech.failed && <p role="alert" className="text-sm text-danger">{t("mic_failed")}</p>}
        <Button variant="soft" disabled={!text.trim()} icon={<Sparkle size={16} />} onClick={() => void read()}>{t("understand")}</Button>

        {heard && (
          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-2xl bg-raised p-4">
            <p className="mb-2 text-sm font-bold">{t("understood")}</p>
            <div className="flex flex-wrap gap-1.5">
              {heard.place && <Badge tone="accent">{t("found_place", { name: (lang === "ta" && heard.place.ta) || heard.place.name })}</Badge>}
              {heard.injured !== null && <Badge tone="warn">{t("found_hurt", { n: heard.injured })}</Badge>}
              {heard.vehicles.map(v => <Badge key={v}>{t("veh_" + v)}</Badge>)}
              {heard.signs.map(s => <Badge key={s} tone="danger">{t("sign_" + s)}</Badge>)}
            </div>
          </motion.div>
        )}

        <div>
          <p className="mb-1.5 text-[13px] font-semibold text-muted">{t("hurt_count")}</p>
          <div className="flex gap-2">
            {[1, 2, 3, 4].map(n => (
              <Button key={n} variant={hurt === n ? "primary" : "soft"} className="flex-1" aria-pressed={hurt === n} onClick={() => setHurt(hurt === n ? 0 : n)}>{n === 4 ? "4+" : n}</Button>
            ))}
          </div>
        </div>
      </Card>

      {problem && <p role="alert" className="rounded-2xl bg-danger/10 px-4 py-3 text-sm font-semibold text-danger">{problem}</p>}
      <Button block size="lg" variant="danger" loading={busy} icon={<Send size={19} />} onClick={() => void send()} className="!h-16 !text-lg">{t("send_report")}</Button>
    </div>
  );
}
