/* Routes. Public screens load first; staff screens and charts load only when opened. */
import { MotionConfig } from "framer-motion";
import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { DemoNotice } from "./components/common/DemoNotice";
import { SearchDialog } from "./components/common/SearchDialog";
import { buttonClass, Skeleton } from "./components/common/ui";
import { PlacePicker } from "./components/emergency/PlacePicker";
import { SosFlow } from "./components/emergency/SosFlow";
import { RequireRole } from "./components/navigation/RequireRole";
import { Toaster } from "./components/notifications/Toaster";
import { useReference } from "./context/reference";
import { usePrefs, useSession, useUi } from "./context/store";
import { CitizenLayout } from "./layouts/CitizenLayout";
import Assistant from "./pages/Citizen/Assistant";
import Cameras from "./pages/Citizen/Cameras";
import Help from "./pages/Citizen/Help";
import CitizenHome from "./pages/Citizen/Home";
import Nearby from "./pages/Citizen/Nearby";
import Quiz from "./pages/Citizen/Quiz";
import Report from "./pages/Citizen/Report";
import Reports from "./pages/Citizen/Reports";
import Landing from "./pages/Landing/Landing";
import Login from "./pages/Login/Login";
import { publicApi } from "./services/api";

const ControlRoomLayout = lazy(() => import("./layouts/ControlRoomLayout"));
const HospitalLayout = lazy(() => import("./layouts/HospitalLayout"));
const Overview = lazy(() => import("./pages/ControlRoom/Overview"));
const LiveMap = lazy(() => import("./pages/ControlRoom/LiveMap"));
const Incidents = lazy(() => import("./pages/ControlRoom/Incidents"));
const Hospitals = lazy(() => import("./pages/ControlRoom/Hospitals"));
const Coverage = lazy(() => import("./pages/ControlRoom/Coverage"));
const Admin = lazy(() => import("./pages/ControlRoom/Admin"));
const CCTV = lazy(() => import("./pages/CCTV/CCTV"));
const Analytics = lazy(() => import("./pages/Analytics/Analytics"));
const desk = () => import("./pages/Hospital/Desk");
const Incoming = lazy(() => desk().then(m => ({ default: m.Incoming })));
const Facility = lazy(() => desk().then(m => ({ default: m.Facility })));
const DeskHistory = lazy(() => desk().then(m => ({ default: m.DeskHistoryPage })));

function Globals() {
  const lang = usePrefs(s => s.lang);
  const load = useReference(s => s.load);
  const setUser = useSession(s => s.setUser);
  const { pathname } = useLocation();

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => {
    const retry = () => void load().catch(() => {});
    retry();
    window.addEventListener("online", retry);
    return () => window.removeEventListener("online", retry);
  }, [load]);
  useEffect(() => { void publicApi.me().then(r => setUser(r.user)).catch(() => setUser(null)); }, [setUser]);
  // Moving to another screen closes anything floating over the last one.
  useEffect(() => { useUi.getState().setPlacePicker(false); useUi.getState().setSearch(false); }, [pathname]);
  return <><SosFlow /><PlacePicker /><SearchDialog /><Toaster /></>;
}

/* The front page carries the same warning beside its SOS button, not across the top. */
function TopNotice() {
  return useLocation().pathname === "/" ? null : <DemoNotice />;
}

const NotFound = () => (
  <div className="grid min-h-dvh place-items-center p-6 text-center">
    <div>
      <p className="font-display text-6xl font-extrabold text-muted">404</p>
      <p className="mt-2 font-semibold">There is no screen here.</p>
      <div className="mt-5 flex justify-center gap-3">
        <Link to="/" className={buttonClass("primary")}>Home</Link>
        <a href="tel:108" className={buttonClass("outline-danger")}>Call 108</a>
      </div>
    </div>
  </div>
);

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <TopNotice />
        <Suspense fallback={<div className="space-y-4 p-6"><Skeleton className="h-16" /><Skeleton className="h-80" /></div>}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/app" element={<CitizenLayout />}>
              <Route index element={<CitizenHome />} />
              <Route path="nearby" element={<Nearby />} />
              <Route path="cameras" element={<Cameras />} />
              <Route path="report" element={<Report />} />
              <Route path="assistant" element={<Assistant />} />
              <Route path="reports" element={<Reports />} />
              <Route path="reports/:id" element={<Reports />} />
              <Route path="help" element={<Help />} />
              <Route path="quiz" element={<Quiz />} />
            </Route>
            <Route path="/drill" element={<Navigate replace to="/app/quiz" />} />
            <Route path="/control" element={<RequireRole as="control" roles={["state", "district", "dispatcher"]}><ControlRoomLayout /></RequireRole>}>
              <Route index element={<Overview />} />
              <Route path="map" element={<LiveMap />} />
              <Route path="incidents" element={<Incidents />} />
              <Route path="incidents/:id" element={<Incidents />} />
              <Route path="cctv" element={<CCTV />} />
              <Route path="hospitals" element={<Hospitals />} />
              <Route path="analytics" element={<Analytics />} />
              <Route path="coverage" element={<Coverage />} />
              <Route path="admin" element={<Admin />} />
            </Route>
            <Route path="/hospital" element={<RequireRole as="hospital" roles={["hospital", "state", "district", "dispatcher"]}><HospitalLayout /></RequireRole>}>
              <Route index element={<Incoming />} />
              <Route path="facility" element={<Facility />} />
              <Route path="history" element={<DeskHistory />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
        <Globals />
      </BrowserRouter>
    </MotionConfig>
  );
}
