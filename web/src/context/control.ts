/* What every control-room screen shares: the live state and a way to act on it. */
import { createContext, useContext } from "react";
import type { StaffState } from "../services/types";

export interface Control {
  state: StaffState;
  /* Runs an action, then fetches the new state. Errors are shown as a notice. Returns true when it worked. */
  run: (action: () => Promise<unknown>, done?: string) => Promise<boolean>;
  refresh: () => Promise<void>;
  lost: boolean;
}

export const ControlContext = createContext<Control | null>(null);
export function useControl() {
  const value = useContext(ControlContext);
  if (!value) throw new Error("useControl is only for control-room screens");
  return value;
}
