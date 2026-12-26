/* The shapes the Python server returns (firstdoor/live.py). */

export type Role = "state" | "district" | "dispatcher" | "hospital";
export interface User { username: string; role: Role; district: string; hospital_id: string }

export type PlaceKind = "town" | "hospital" | "police" | "fire" | "ambulance" | "repair" | "puncture" | "showroom";
export interface Place {
  id: string; kind: PlaceKind; name: string; ta: string; lat: number; lon: number; phone: string;
  flags: string[]; district: string; address?: string; km?: number;
}
export interface District { name: string; ta: string }
export interface MapShapes { outline: [number, number][][]; roads: [number, number][][] }

export type YesNo = "yes" | "no" | "unknown";
export type Checked = Record<string, { on: string; caps: Record<string, YesNo> }>;

export type Status = "alert" | "confirmed" | "asking" | "accepted" | "arrived" | "rejected" | "no_hospital";
export type Priority = "high" | "medium" | "low";
export type Category = "airway_bleeding" | "head" | "fracture" | "unsure";

export interface Door {
  id: string; name: string; minutes: number; source: "road" | "estimate"; checked: boolean; checked_on: string;
  lat: number; lon: number; phone: string;
}
export type Stage = "on_way" | "at_scene" | "to_hospital" | "at_hospital" | "stood_down" | "free";
export interface Unit { id: string; name: string; kind: "ALS" | "BLS"; stage: Stage; minutes_left: number; lat: number; lon: number; simulated: boolean }
export interface MediaItem { file: string; kind: "image" | "video" | "audio" }
export interface Step { t: number; what: string; note?: string }
export interface Coming { vehicle: string; t: number }

export interface PublicIncident {
  id: string; status: Status; place: string; district: string; road: string; lat: number; lon: number;
  priority: Priority; category: Category | null; answers: Record<string, string> | null;
  asking: Door | null; then: Door | null; backup: Door | null; reason: string; coming: Coming | null;
  ambulance: Unit | null; turned_away: { name: string; state: string }[]; reports: number; media: number;
  steps: Step[]; merged?: boolean;
}

export interface Report { t: number; source: string; injured?: number; vehicles?: string; note?: string }
export interface Claim { hospital_id: string; name: string; why: string; reason: string; t: number; state: "pending" | "confirmed" | "dismissed" }
export interface Ranked {
  id: string; name: string; minutes: number; score: number; level: string;
  parts: { time: number; capability: number; receiving: number; fresh: number };
}

export interface Incident {
  id: string; source: string; place: string; district: string; road: string; lat: number; lon: number;
  detail: { vehicles?: number; two_wheeler?: boolean; person_down?: boolean; raised_by?: string; clip?: { frames: number; fps: number } };
  status: Status; priority: Priority; category: Category | null; answers: Record<string, string> | null;
  ambulance: (Partial<Unit> & { id: string; name: string; kind: "ALS" | "BLS"; minutes: number }) | null;
  asking: Door | null; then: Door | null; backup: Door | null; reason: string;
  refused: { id: string; why: string }[]; events: Step[]; turned_away: Claim[]; coming: Coming | null;
  position?: { lat: number; lon: number; t: number }; reports: Report[]; media?: MediaItem[];
  sources: string[]; progress: Unit | null; route?: [number, number][] | null; ranking?: Ranked[];
  merged_into?: string; merged_from?: string[];
}

export interface Feed {
  running?: boolean; finished?: boolean; error?: string; seconds?: number; duration?: number;
  people?: number; vehicles?: number; speed?: number;
}
export interface Camera { id: string; name: string; lat: number; lon: number; video: boolean; feed: Feed | null }
export interface FleetUnit { id: string; name: string; kind: "ALS" | "BLS"; lat: number; lon: number; busy: boolean; stage: Stage }

export interface StaffState {
  user: User; period: "day" | "night"; T: number; doctor_reviewed: boolean; detector: boolean;
  ambulances: FleetUnit[]; cameras: Camera[]; incidents: Incident[];
  refusals: Record<string, string[]>; refusal_reasons: Record<string, string>; vehicles: Record<string, string>;
}

export interface Timing { seconds: number | null; n: number }
export interface SeriesPoint {
  t: number; lat: number; lon: number; district: string; priority: string; source: string; synthetic: boolean;
  accept_s?: number; arrive_s?: number;  // seconds from the first report, for recorded incidents that got that far
}
export interface Analytics {
  metrics: {
    total: number; by_status: Record<string, number>; by_source: Record<string, number>;
    by_district: Record<string, number>; by_priority: Record<string, number>; merged: number;
    to_verify: Timing; to_ask: Timing; to_accept: Timing; to_arrive: Timing;
    camera: { alerts: number; rejected: number };
  };
  practice: number;
  hotspots: { lat: number; lon: number; count: number; night_share: number; road: string; note: string; synthetic: boolean; place: string }[];
  drill: { n: number; correct: number; phone_checked: number };
  checked: number;
  series: SeriesPoint[];
}

export interface HospitalChecks {
  checks: Record<string, { caps: Record<string, YesNo>; checked_on: string; checked_by: string; note: string }>;
  stale_days: number; today: string;
}
export interface CallNext { id: string; name: string; phone: string; score: number; towns: number; incidents: number; why: string }
export interface Coverage { period: "day" | "night"; centres: { id: string; name: string; lat: number; lon: number; basis: "map" | "checked" }[]; towns: [number, number, string][] }
export interface AuditRow { n: number; time: number; username: string; action: string; detail: string }

export interface DeskRequest {
  id: string; status: Status; place: string; category: Category | null; priority: Priority; coming: Coming | null;
  position?: { lat: number; lon: number; t: number }; media?: MediaItem[]; detail: Incident["detail"];
  minutes: number; reports: Report[]; ambulance: Unit | null; lat: number; lon: number; seen: boolean;
}
export interface DeskHistory { id: string; place: string; category: Category | null; outcome: string; why: string; t: number }
export interface Desk {
  user: User; hospital: { id: string; name: string; phone: string; lat: number; lon: number } | null;
  requests: DeskRequest[]; waiting: { id: string; name: string }[]; refused: string[];
  caps: Record<string, YesNo>; checked_on: string; reasons: Record<string, string>; vehicles: Record<string, string>;
  history: DeskHistory[];
}

export interface Overview { active: number; accepted: number; total: number; checked: number; ambulances_free: number; ambulances: number }
export interface Understood {
  place: { name: string; ta: string; lat: number; lon: number } | null; injured: number | null;
  vehicles: string[]; signs: string[]; answers: Record<string, string>; accident: boolean;
}
export interface Answer { text: string; places: (Place & { km: number })[]; action: "report" | null }
export interface Strings { language_name: string; app: Record<string, string>; helper: Record<string, string> }
export interface DrillQuestion { key: string; category: Category; town: string; town_ta: string; choices: { id: string; name: string; km: number }[] }
export interface DrillResult { correct: boolean; right: string; right_id: string; why: string; basis: "map" | "phone"; category: Category }
