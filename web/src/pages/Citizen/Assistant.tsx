/* The help chat. It follows fixed keyword rules on the server; nothing here is a language model. */
import { AnimatePresence, motion } from "framer-motion";
import { Bot, Mic, Send, Siren, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Button, cx } from "../../components/common/ui";
import { PlaceRow } from "../../components/emergency/parts";
import { useReference } from "../../context/reference";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { useSpeech } from "../../hooks/speech";
import { publicApi } from "../../services/api";
import type { Answer } from "../../services/types";

interface Message { id: number; mine: boolean; text: string; answer?: Answer }
let talk: Message[] = [];  // kept while the app is open, so leaving the screen does not lose it

export default function Assistant() {
  const t = useT();
  useTitle(t("ask_title"));
  const lang = usePrefs(s => s.lang), spot = usePrefs(s => s.spot);
  const helper = useReference(s => s.strings?.[lang]?.helper);
  const openSos = useUi(s => s.openSos);
  const [messages, setMessages] = useState<Message[]>(talk);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const speech = useSpeech(setText);
  useEffect(() => { talk = messages; end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, busy]);

  const ask = async (question: string) => {
    if (!question.trim() || busy) return;
    setText("");
    setMessages(m => [...m, { id: Date.now(), mine: true, text: question }]);
    setBusy(true);
    try {
      const answer = await publicApi.ask(question.slice(0, 300), lang, spot ?? undefined);
      setMessages(m => [...m, { id: Date.now() + 1, mine: false, text: answer.text, answer }]);
    } catch (e) {
      setMessages(m => [...m, { id: Date.now() + 1, mine: false, text: (e as Error).message + ". " + t("call_108") }]);
    } finally { setBusy(false); }
  };

  // A question tapped on the home screen arrives as ?q= and is asked once.
  const [params, setParams] = useSearchParams();
  const asked = params.get("q");
  const waiting = useRef("");
  useEffect(() => {
    if (!asked || waiting.current === asked) return;
    waiting.current = asked;
    setParams({}, { replace: true });
    void ask(asked);
  });

  const ideas = lang === "ta" ? ["விபத்து நடந்துள்ளது", "அருகில் மருத்துவமனை", "காவல் நிலையம்", "பஞ்சர் கடை", "என் உரிமைகள்"]
    : ["There is an accident", "Nearest hospital", "Police station", "Puncture shop", "Is treatment free?"];

  return (
    <div className="mx-auto flex max-w-2xl flex-col">
      <div className="mb-4 flex items-center gap-3">
        <span className="grid size-12 place-items-center rounded-2xl bg-accent/12 text-accent"><Bot size={24} /></span>
        <div><h1 className="text-xl font-extrabold">{t("ask_title")}</h1><p className="text-[13px] text-muted">{t("ask_sub")}</p></div>
      </div>

      <div className="min-h-[40dvh] space-y-3 pb-32 lg:pb-24" aria-live="polite">
        <div className="max-w-[85%] rounded-[20px] rounded-tl-md border border-line bg-surface px-4 py-3 text-[15px]">{helper?.menu ?? t("ask_sub")}</div>
        <AnimatePresence initial={false}>
          {messages.map(m => (
            <motion.div key={m.id} initial={{ opacity: 0, y: 12, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} className={cx("flex", m.mine && "justify-end")}>
              <div className={cx("max-w-[92%] space-y-2", m.mine && "max-w-[85%]")}>
                <p className={cx("whitespace-pre-line rounded-[20px] px-4 py-3 text-[15px]", m.mine ? "rounded-tr-md bg-accent text-accent-ink" : "rounded-tl-md border border-line bg-surface")}>{m.text}</p>
                {m.answer?.action === "report" && <Button block size="lg" variant="danger" icon={<Siren size={19} />} onClick={openSos}>{t("sos_open")}</Button>}
                {!!m.answer?.places.length && <ul className="space-y-2">{m.answer.places.map(p => <PlaceRow key={p.id} place={p} />)}</ul>}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {busy && <div className="flex w-16 gap-1 rounded-[20px] border border-line bg-surface px-4 py-4">{[0, 1, 2].map(i => <motion.span key={i} className="size-1.5 rounded-full bg-muted" animate={{ opacity: [0.2, 1, 0.2] }} transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }} />)}</div>}
        <div ref={end} />
      </div>

      <div className="fixed inset-x-0 bottom-[5.25rem] z-[900] border-t border-line bg-bg px-3 py-2.5 after:absolute after:inset-x-0 after:top-full after:h-8 after:bg-bg lg:bottom-0 lg:after:hidden">
        <div className="mx-auto max-w-2xl">
          <div className="mb-2 flex gap-2 overflow-x-auto no-bar">
            {ideas.map(q => <button key={q} type="button" onClick={() => void ask(q)} className="shrink-0 rounded-full border border-line bg-surface px-3.5 py-1.5 text-[13px] font-semibold hover:border-accent">{q}</button>)}
          </div>
          <form className="flex gap-2" onSubmit={e => { e.preventDefault(); void ask(text); }}>
            {speech.supported && (
              <button type="button" aria-label={t("mic")} onClick={() => (speech.listening ? speech.stop() : speech.start(lang === "ta" ? "ta-IN" : "en-IN"))}
                className={cx("grid size-12 shrink-0 place-items-center rounded-full border", speech.listening ? "border-danger bg-danger text-white" : "border-line bg-surface text-muted")}>
                {speech.listening ? <Square size={17} /> : <Mic size={19} />}
              </button>
            )}
            <input value={text} onChange={e => setText(e.target.value)} maxLength={300} placeholder={t("ask_placeholder")} aria-label={t("ask_placeholder")}
              className="h-12 min-w-0 flex-1 rounded-full border border-line bg-surface px-5 focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15" />
            <Button type="submit" className="!size-12 !px-0" aria-label={t("send")} disabled={!text.trim()} loading={busy}>{!busy && <Send size={18} />}</Button>
          </form>
        </div>
      </div>
    </div>
  );
}
