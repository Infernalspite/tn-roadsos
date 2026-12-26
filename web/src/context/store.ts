/* Shared state: preferences, the signed-in user, this phone's own reports and on-screen notices. */
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Lang } from "../data/i18n";
import type { User } from "../services/types";

export interface Spot { lat: number; lon: number; name: string; source: "gps" | "town" | "map" }
export interface OwnReport { id: string; token: string; t: number; place: string }
export interface Queued { lat: number; lon: number; t: number; note?: string; injured?: number }

interface Prefs {
  lang: Lang; sound: boolean; spot: Spot | null; reports: OwnReport[]; queue: Queued[]; family: string;
  phone: string; username: string;
  order: Record<string, string[]>;  // tiles the person has rearranged
  set: (patch: Partial<Omit<Prefs, "set">>) => void;
}

export const usePrefs = create<Prefs>()(persist(
  set => ({ lang: "en", sound: false, spot: null, reports: [], queue: [], family: "", phone: "", username: "", order: {},
    set: patch => set(patch) }),
  { name: "rs.prefs" },
));

interface Session { user: User | null | undefined; setUser: (user: User | null) => void }
export const useSession = create<Session>(set => ({ user: undefined, setUser: user => set({ user }) }));

export type Tone = "info" | "good" | "warn" | "danger";
export interface Notice { id: number; title: string; body?: string; tone: Tone; at: number; to?: string }
interface Notices {
  toasts: Notice[]; history: Notice[]; unread: number;
  push: (n: Omit<Notice, "id" | "at">) => void; dismiss: (id: number) => void; read: () => void; clear: () => void;
}

let next = 1;
export const useNotices = create<Notices>(set => ({
  toasts: [], history: [], unread: 0,
  push: n => {
    const notice = { ...n, id: next++, at: Date.now() / 1000 };
    set(s => ({ toasts: [...s.toasts.slice(-2), notice], history: [notice, ...s.history].slice(0, 30), unread: s.unread + 1 }));
    if (usePrefs.getState().sound) chime(n.tone);
  },
  dismiss: id => set(s => ({ toasts: s.toasts.filter(t => t.id !== id) })),
  read: () => set({ unread: 0 }),
  clear: () => set({ history: [], toasts: [], unread: 0 }),
}));

/* A short two-note sound, only when the person has switched sound on. */
export function chime(tone: Tone = "info") {
  try {
    const ctx = new AudioContext();
    const notes = tone === "danger" ? [880, 660, 880] : [660, 880];
    notes.forEach((hz, i) => {
      const osc = ctx.createOscillator(), gain = ctx.createGain(), at = ctx.currentTime + i * 0.16;
      osc.frequency.value = hz;
      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(0.12, at + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.15);
      osc.connect(gain).connect(ctx.destination);
      osc.start(at); osc.stop(at + 0.16);
    });
    setTimeout(() => ctx.close(), 900);
  } catch { /* no audio here */ }
}

interface Ui {
  sos: boolean; place: boolean; search: boolean; openSos: () => void; closeSos: () => void;
  setPlacePicker: (open: boolean) => void; setSearch: (open: boolean) => void;
}
export const useUi = create<Ui>(set => ({
  sos: false, place: false, search: false,
  openSos: () => set({ sos: true }), closeSos: () => set({ sos: false }), setPlacePicker: place => set({ place }), setSearch: search => set({ search }),
}));
