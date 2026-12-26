/* The only place the app talks to the network. Swap these to point at another backend. */
import type {
  Analytics, Answer, AuditRow, CallNext, Checked, Coverage, Desk, District, DrillQuestion, DrillResult,
  HospitalChecks, Incident, MapShapes, Overview, Place, PublicIncident, StaffState, Strings, Understood, User, YesNo,
} from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new ApiError("No connection to TN RoadSOS", 0);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError((data as { error?: string }).error || response.statusText, response.status);
  return data as T;
}

const q = encodeURIComponent;

export const publicApi = {
  strings: () => request<Record<string, Strings>>("/api/strings"),
  places: () => request<{ fetched: string; places: Place[] }>("/api/places"),
  map: () => request<MapShapes>("/api/map"),
  districts: () => request<District[]>("/api/districts"),
  checked: () => request<Checked>("/api/checked"),
  overview: () => request<Overview>("/api/overview"),
  me: () => request<{ user: User | null }>("/api/me"),
  understand: (text: string, at?: { lat: number; lon: number }) => request<Understood>("/api/understand", { text, ...at }),
  ask: (text: string, lang: string, at?: { lat: number; lon: number }) => request<Answer>("/api/ask", { text, lang, ...at }),
  drill: () => request<DrillQuestion>("/api/drill"),
  grade: (key: string, chosen: string) => request<DrillResult>("/api/drill", { key, chosen }),
};

export interface Observations { injured?: number; vehicles?: string; note?: string }
export interface Ref { id: string; token: string }

export const sceneApi = {
  report: (lat: number, lon: number, seen: Observations = {}) =>
    request<{ incident: PublicIncident; token: string }>("/api/report", { lat, lon, ...seen }),
  mine: (ref: Ref) => request<PublicIncident>(`/api/mine?id=${q(ref.id)}&token=${q(ref.token)}`),
  answer: (ref: Ref, answers: Record<string, string>) => request<PublicIncident>("/api/answer", { ...ref, answers }),
  details: (ref: Ref, seen: Observations) => request<PublicIncident>("/api/details", { ...ref, ...seen }),
  coming: (ref: Ref, vehicle: string) => request<PublicIncident>("/api/coming", { ...ref, vehicle }),
  position: (ref: Ref, lat: number, lon: number) => request<PublicIncident>("/api/position", { ...ref, lat, lon }),
  turnedAway: (ref: Ref, hospital_id: string, why: string) => request<PublicIncident>("/api/turned_away", { ...ref, hospital_id, why }),
  async upload(ref: Ref, file: File) {
    const byEnding: Record<string, string> = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp",
      mp4: "video/mp4", mov: "video/quicktime", webm: "video/webm", m4a: "audio/mp4", mp3: "audio/mpeg", ogg: "audio/ogg", wav: "audio/wav" };
    const type = file.type || byEnding[file.name.split(".").pop()!.toLowerCase()] || "";
    const response = await fetch(`/api/media/${ref.id}?token=${q(ref.token)}`, { method: "POST", headers: { "Content-Type": type }, body: file });
    if (!response.ok) throw new ApiError((await response.json().catch(() => ({ error: "not sent" }))).error, response.status);
  },
};

export const staffApi = {
  login: (username: string, password: string) => request<{ user: User }>("/api/login", { username, password }),
  logout: () => request<{ ok: boolean }>("/api/logout", {}),
  state: () => request<StaffState>("/api/state"),
  analytics: () => request<Analytics>("/api/analytics"),
  callNext: () => request<CallNext[]>("/api/callnext"),
  hospitals: () => request<HospitalChecks>("/api/hospitals"),
  coverage: (period: "day" | "night") => request<Coverage>(`/api/coverage?period=${period}`),
  audit: () => request<AuditRow[]>("/api/audit"),
  users: () => request<User[]>("/api/users"),
  createUser: (user: { username: string; password: string; role: string; district?: string; hospital_id?: string }) =>
    request<{ ok: boolean }>("/api/users", user),
  report: (lat: number, lon: number, seen: Observations & { source: string }) =>
    request<{ incident: PublicIncident }>("/api/report", { lat, lon, ...seen }),
  answer: (id: string, answers: Record<string, string>) => request<Incident>("/api/answer", { id, answers }),
  confirm: (id: string) => request<Incident>("/api/confirm", { id }),
  reject: (id: string) => request<Incident>("/api/reject", { id }),
  arrived: (id: string) => request<Incident>("/api/arrived", { id }),
  redirect: (id: string, hospital_id: string) => request<Incident>("/api/redirect", { id, hospital_id }),
  decide: (id: string, number: number, confirmed: boolean) => request<Incident>("/api/decide", { id, number, confirmed }),
  merge: (id: string, other: string) => request<Incident>("/api/merge", { id, other }),
  assign: (id: string, ambulance_id: string) => request<Incident>("/api/assign", { id, ambulance_id }),
  reply: (id: string, hospital_id: string, accept: boolean, why?: string) =>
    request<unknown>("/api/reply", { id, hospital_id, accept, ...(why ? { why } : {}) }),
  restore: (hospital_id: string) => request<unknown>("/api/restore", { hospital_id }),
  seen: (id: string, hospital_id: string) => request<unknown>("/api/seen", { id, hospital_id }),
  check: (hospital_id: string, caps: Record<string, YesNo>, note: string) => request<unknown>("/api/check", { hospital_id, caps, note }),
  camera: (camera_id: string, action: "start" | "stop") => request<unknown>("/api/camera", { camera_id, action }),
  cameraStats: (id: string) => request<CameraStats>(`/api/camera/stats?id=${q(id)}`),
  practice: (action: "load" | "clear") => request<unknown>("/api/practice", { action }),
  reset: () => request<unknown>("/api/reset", {}),
  desk: (hospital = "") => request<Desk>(`/api/desk?hospital=${q(hospital)}`),
};

export interface CameraStats {
  now: Record<string, number>; total: Record<string, number>; speed: number[]; stopped: number[]; stood: number;
  alerts: number; most_at_once: number; seconds: number; heat: number[][]; zones: number[];
}
