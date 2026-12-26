/* The data that rarely changes: map, places, wording. Kept on the device so it survives a lost signal. */
import { create } from "zustand";
import { publicApi } from "../services/api";
import type { Checked, District, MapShapes, Place, Strings } from "../services/types";

interface Reference {
  strings: Record<string, Strings> | null; places: Place[]; towns: Place[]; map: MapShapes | null;
  districts: District[]; checked: Checked; ready: boolean; stale: boolean;
  load: () => Promise<void>; refreshChecked: () => Promise<void>;
}

async function kept<T>(name: string, fetcher: () => Promise<T>): Promise<{ value: T; stale: boolean }> {
  try {
    const value = await fetcher();
    try { localStorage.setItem("rs.data." + name, JSON.stringify(value)); } catch { /* full or blocked */ }
    return { value, stale: false };
  } catch (error) {
    let copy: string | null = null;
    try { copy = localStorage.getItem("rs.data." + name); } catch { /* blocked */ }
    if (copy) return { value: JSON.parse(copy) as T, stale: true };
    throw error;
  }
}

let loading: Promise<void> | null = null;

export const useReference = create<Reference>((set, get) => ({
  strings: null, places: [], towns: [], map: null, districts: [], checked: {}, ready: false, stale: false,
  load: () => loading ??= (async () => {
    const [strings, places, checked, districts] = await Promise.all([
      kept("strings", publicApi.strings), kept("places", publicApi.places),
      kept("checked", publicApi.checked), kept("districts", publicApi.districts),
    ]);
    set({
      strings: strings.value, places: places.value.places, towns: places.value.places.filter(p => p.kind === "town"),
      checked: checked.value, districts: districts.value, ready: true, stale: places.stale,
    });
    // The road lines are large and only decorate the map, so they arrive after the screen is usable.
    const map = await kept("map", publicApi.map).catch(() => null);
    if (map) set({ map: map.value });
  })().catch(error => { loading = null; throw error; }),
  refreshChecked: async () => {
    if (!get().ready) return;
    const checked = await kept("checked", publicApi.checked);
    set({ checked: checked.value });
  },
}));
