/* One press from anywhere. Calling and texting are there at once; the alert goes after a short,
   cancellable countdown once the location is known, or immediately with "Send now". */
import { motion } from "framer-motion";
import { CircleCheck, Copy, MapPin, MessageSquareText, Send, WifiOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { usePrefs, useUi } from "../../context/store";
import { useLocate, useT } from "../../hooks";
import { sendReport, type Sent } from "../../services/reporting";
import { mapLink, sms } from "../../utils/geo";
import { DemoNotice } from "../common/DemoNotice";
import { Modal } from "../common/Modal";
import { Button, buttonClass } from "../common/ui";
import { CallButtons } from "./parts";
import { PlaceFields } from "./PlacePicker";

const SECONDS = 5;

export function SosFlow() {
  const open = useUi(s => s.sos), close = useUi(s => s.closeSos);
  const t = useT();
  return (
    <Modal open={open} onClose={close} title={t("confirm_title")}>
      <DemoNotice className="mb-4 rounded-2xl" />
      <Steps />
    </Modal>
  );
}

function Steps() {
  const t = useT();
  const close = useUi(s => s.closeSos);
  const spot = usePrefs(s => s.spot), family = usePrefs(s => s.family);
  const { locate, state: locating } = useLocate();
  const go = useNavigate();
  const [left, setLeft] = useState(SECONDS);
  const [held, setHeld] = useState(false);
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState<Sent | null>(null);
  const [looked, setLooked] = useState(false);
  const [copied, setCopied] = useState(false);
  const sent = useRef(false);

  // A fresh GPS fix each time SOS opens: yesterday's town would send help to the wrong place.
  useEffect(() => { void locate().finally(() => setLooked(true)); }, [locate]);

  const send = useCallback(async () => {
    const at = usePrefs.getState().spot;
    if (sent.current || !at) return;
    sent.current = true;
    setSending(true);
    const result = await sendReport(at);
    setSending(false);
    if (result.kind === "sent") { setDone(result); setTimeout(() => { close(); go("/app/reports/" + result.id); }, 900); }
    else { setDone(result); sent.current = result.kind === "queued"; }
  }, [close, go]);

  // The countdown only runs on a location the person can see and that was fixed just now or chosen here.
  const ready = looked && !!spot && !held && !done && !sending && locating !== "busy";
  const counting = ready && spot.source === "gps" && locating === "idle";
  useEffect(() => {
    if (!counting) return;
    if (left <= 0) { void send(); return; }
    const timer = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(timer);
  }, [counting, left, send]);

  if (done?.kind === "sent") return (
    <div className="flex flex-col items-center py-6 text-center">
      <motion.div initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 300, damping: 18 }} className="text-ok"><CircleCheck size={72} /></motion.div>
      <p className="mt-3 font-display text-xl font-extrabold">{t("sent_title")}</p>
      {done.merged && <p className="mt-1 text-sm text-muted">{t("merged")}</p>}
    </div>
  );

  const body = spot ? t("sms_body", { link: mapLink(spot) }) : "";
  return (
    <div className="space-y-4">
      <CallButtons />

      {done?.kind === "queued" && (
        <p role="alert" className="flex gap-2.5 rounded-2xl bg-warn/10 p-3.5 text-sm font-medium text-warn"><WifiOff size={18} className="shrink-0" />{t("send_failed")}</p>
      )}
      {done?.kind === "refused" && <p role="alert" className="rounded-2xl bg-danger/10 p-3.5 text-sm font-medium text-danger">{done.message}</p>}

      {spot && (
        <div className="flex items-center gap-3 rounded-2xl bg-raised px-4 py-3">
          <MapPin size={20} className="shrink-0 text-accent" />
          <div className="min-w-0">
            <p className="truncate font-semibold">{spot.name ? t("near", { name: spot.name }) : t("your_location")}</p>
            <p className="text-xs tabular-nums text-muted">{spot.lat.toFixed(5)}, {spot.lon.toFixed(5)}</p>
          </div>
          <button type="button" className="ml-auto shrink-0 text-[13px] font-semibold text-accent" onClick={() => { setHeld(true); usePrefs.getState().set({ spot: null }); }}>{t("change_place")}</button>
        </div>
      )}

      {!spot && looked && <><p className="font-display font-bold">{t("where_first")}</p><PlaceFields onDone={() => setHeld(false)} /></>}

      {spot && done?.kind !== "queued" && (
        <>
          <p className="text-center text-sm text-muted">{t("confirm_sub")}</p>
          <Button block size="lg" variant="danger" loading={sending} onClick={() => void send()} icon={<Send size={18} />} className="relative overflow-hidden !h-16 !text-lg">
            {sending ? t("sending") : t("send_now")}
          </Button>
          {counting && (
            <div role="status" className="space-y-1.5">
              <div className="h-1.5 overflow-hidden rounded-full bg-raised">
                <motion.div className="h-full bg-danger" initial={{ width: "0%" }} animate={{ width: "100%" }} transition={{ duration: SECONDS, ease: "linear" }} />
              </div>
              <p className="text-center text-[13px] font-semibold text-danger">{t("sending_in", { n: left })}</p>
            </div>
          )}
        </>
      )}

      {spot && (
        <div className="grid grid-cols-2 gap-2.5">
          <a href={sms(family, body)} className={buttonClass("soft", "md", true)}><MessageSquareText size={17} />{t("text_location")}</a>
          <Button variant="soft" icon={<Copy size={17} />} onClick={() => { void navigator.clipboard?.writeText(mapLink(spot)).then(() => setCopied(true)); }}>
            {copied ? t("copied") : t("copy_location")}
          </Button>
        </div>
      )}
      <Button block variant="ghost" onClick={close}>{done ? t("close") : t("cancel")}</Button>
    </div>
  );
}
