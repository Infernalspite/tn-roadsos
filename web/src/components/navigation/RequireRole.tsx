/* Screens for staff send everyone else to sign in. The server checks again on every request. */
import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useSession } from "../../context/store";
import type { Role } from "../../services/types";
import { Skeleton } from "../common/ui";

export function RequireRole({ roles, as, children }: { roles: Role[]; as: "control" | "hospital"; children: ReactNode }) {
  const user = useSession(s => s.user);
  const { pathname } = useLocation();
  if (user === undefined) return <div className="space-y-4 p-6"><Skeleton className="h-16" /><Skeleton className="h-64" /></div>;
  if (!user || !roles.includes(user.role)) return <Navigate replace to={`/login?role=${as}&next=${encodeURIComponent(pathname)}`} />;
  return children;
}
