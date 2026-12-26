/* Speech to text in Tamil or English, using what the browser already has. Nothing where it has none. */
import { useRef, useState } from "react";

type Recogniser = {
  lang: string; interimResults: boolean; continuous: boolean; start: () => void; stop: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onend: (() => void) | null; onerror: (() => void) | null;
};

export function useSpeech(onText: (text: string) => void) {
  const Engine = (window as unknown as { SpeechRecognition?: new () => Recogniser; webkitSpeechRecognition?: new () => Recogniser });
  const Make = Engine.SpeechRecognition ?? Engine.webkitSpeechRecognition;
  const [listening, setListening] = useState(false);
  const [failed, setFailed] = useState(false);
  const current = useRef<Recogniser | null>(null);
  return {
    supported: !!Make, listening, failed,
    start(lang: "ta-IN" | "en-IN") {
      if (!Make) return;
      const r = new Make();
      r.lang = lang; r.interimResults = true; r.continuous = false;
      r.onresult = e => onText(Array.from(e.results).map(x => x[0].transcript).join(" "));
      r.onend = () => setListening(false);
      r.onerror = () => { setFailed(true); setListening(false); };
      current.current = r;
      setFailed(false); setListening(true);
      try { r.start(); } catch { setListening(false); setFailed(true); }
    },
    stop() { current.current?.stop(); setListening(false); },
  };
}
