/* Three ways in. A witness never has to sign in; staff use the logins the server already keeps. */
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Building2, CircleCheck, Eye, EyeOff, Lock, Radio, Siren, UserRound } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { LangToggle, Logo, ThemeToggle } from "../../components/common/controls";
import { Modal } from "../../components/common/Modal";
import { NetworkBackground } from "../../components/common/NetworkBackground";
import { Button, cx, Input, Label } from "../../components/common/ui";
import { usePrefs, useSession, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { staffApi } from "../../services/api";
import type { User } from "../../services/types";

type Choice = "control" | "hospital";

export const homeFor = (user: User) => (user.role === "hospital" ? "/hospital" : "/control");

export default function Login() {
  const t = useT();
  useTitle(t("sign_in"));
  const [params, setParams] = useSearchParams();
  const asked = params.get("role");
  const role: Choice | null = asked === "control" || asked === "hospital" ? asked : null;
  const openSos = useUi(s => s.openSos);
  const user = useSession(s => s.user);

  const pick = (next: Choice | null) => {
    const copy = new URLSearchParams(params);
    if (next) copy.set("role", next); else copy.delete("role");
    setParams(copy, { replace: true });
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
      <aside className="relative hidden overflow-hidden panel m-3 rounded-[32px] lg:flex lg:flex-col lg:justify-between lg:p-10">
        <NetworkBackground className="absolute inset-0 m-auto h-[92%] opacity-70" />
        <div className="absolute inset-0 bg-gradient-to-t from-panel via-transparent to-panel/60" aria-hidden />
        <Link to="/" className="relative flex items-center gap-3"><img src="/icon.svg" alt="" className="size-10" /><span className="font-display text-lg font-extrabold">TN RoadSOS</span></Link>
        <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2, duration: 0.6 }} className="relative">
          <p className="max-w-md font-display text-4xl font-extrabold leading-tight">{t("tagline")}</p>
          <p className="mt-3 max-w-md text-muted">{t("hero_sub")}</p>
        </motion.div>
      </aside>

      <main className="flex min-w-0 flex-col px-5 py-5 [overflow-wrap:anywhere] sm:px-10">
        <div className="flex items-center gap-2">
          <div className="lg:hidden"><Logo /></div>
          <div className="ml-auto flex gap-2"><LangToggle /><ThemeToggle /></div>
        </div>

        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-8">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={user ? "in" : role ?? "pick"} initial={{ opacity: 0, x: 26 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -26 }} transition={{ duration: 0.2 }}>
              {user ? <SignedIn user={user} /> : role ? <Form role={role} onBack={() => pick(null)} /> : <Roles onPick={pick} />}
            </motion.div>
          </AnimatePresence>
        </div>

        <div className="mx-auto w-full max-w-md rounded-[24px] border border-danger/30 bg-danger/6 p-4">
          <p className="mb-3 text-center text-sm font-semibold">{t("emergency_noskip")}</p>
          <Button block size="lg" variant="danger" icon={<Siren size={20} />} onClick={openSos}>{t("sos_open")}</Button>
        </div>
      </main>
    </div>
  );
}

function Roles({ onPick }: { onPick: (role: Choice) => void }) {
  const t = useT();
  const card = "group flex w-full items-center gap-4 rounded-[24px] border border-line bg-surface p-5 text-left transition-all hover:-translate-y-0.5 hover:border-accent hover:shadow-float";
  const inside = (Icon: typeof Radio, key: string) => (
    <>
      <span className="grid size-13 shrink-0 place-items-center rounded-2xl bg-accent/10 text-accent"><Icon size={24} /></span>
      <span className="min-w-0"><span className="block font-display font-bold">{t(key)}</span><span className="block text-[13px] text-muted">{t(key + "_b")}</span></span>
      <ArrowRight size={19} className="ml-auto shrink-0 text-muted transition-transform group-hover:translate-x-1" />
    </>
  );
  return (
    <div>
      <h1 className="mb-5 text-3xl font-extrabold">{t("who_are_you")}</h1>
      <div className="space-y-3">
        <Link to="/app" className={card}>{inside(UserRound, "role_citizen")}</Link>
        <button type="button" className={card} onClick={() => onPick("control")}>{inside(Radio, "role_control")}</button>
        <button type="button" className={card} onClick={() => onPick("hospital")}>{inside(Building2, "role_hospital")}</button>
      </div>
    </div>
  );
}

function SignedIn({ user }: { user: User }) {
  const t = useT();
  const setUser = useSession(s => s.setUser);
  const go = useNavigate();
  return (
    <div className="text-center">
      <CircleCheck size={52} className="mx-auto text-ok" />
      <p className="mt-3 text-xl font-extrabold">{t("signed_in")}: {user.username}</p>
      <p className="text-sm text-muted">{user.role}{user.district && ` · ${user.district}`}</p>
      <Button block size="lg" className="mt-6" onClick={() => go(homeFor(user))}>{t("open_app")}<ArrowRight size={18} /></Button>
      <Button block variant="ghost" className="mt-2" onClick={() => void staffApi.logout().finally(() => setUser(null))}>{t("sign_out")}</Button>
    </div>
  );
}

function Form({ role, onBack }: { role: Choice; onBack: () => void }) {
  const t = useT();
  const remembered = usePrefs(s => s.username), set = usePrefs(s => s.set);
  const setUser = useSession(s => s.setUser);
  const go = useNavigate();
  const [params] = useSearchParams();
  const [username, setUsername] = useState(remembered);
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(!!remembered);
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [forgot, setForgot] = useState(false);
  const [errors, setErrors] = useState<{ username?: string; password?: string; form?: string }>({});
  const [shake, setShake] = useState(0);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const found = { username: username.trim() ? undefined : t("need_user"), password: password ? undefined : t("need_pass") };
    setErrors(found);
    if (found.username || found.password) return setShake(shake + 1);
    setBusy(true);
    try {
      const { user } = await staffApi.login(username.trim(), password);
      set({ username: remember ? username.trim() : "" });
      setDone(true);
      const home = homeFor(user), next = params.get("next");
      setTimeout(() => { setUser(user); go(next?.startsWith(home) ? next : home, { replace: true }); }, 700);
    } catch (error) {
      setErrors({ form: (error as Error).message });
      setShake(shake + 1);
      setBusy(false);
    }
  };

  const Icon = role === "control" ? Radio : Building2;
  return (
    <div>
      <button type="button" onClick={onBack} className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-ink"><ArrowLeft size={16} />{t("back")}</button>
      <div className="mb-6 flex items-center gap-3">
        <span className="grid size-12 place-items-center rounded-2xl bg-accent/10 text-accent"><Icon size={23} /></span>
        <h1 className="text-2xl font-extrabold">{t("role_" + role)}</h1>
      </div>
      <motion.form key={shake} noValidate onSubmit={submit} animate={shake ? { x: [0, -9, 9, -6, 6, 0] } : undefined} transition={{ duration: 0.35 }} className="space-y-4">
        <Label text={t("username")} error={errors.username}>
          <Input autoComplete="username" autoFocus value={username} onChange={e => setUsername(e.target.value)} error={!!errors.username} />
        </Label>
        <Label text={t("password")} error={errors.password}>
          <span className="relative block">
            <Input type={show ? "text" : "password"} autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} error={!!errors.password} className="!pr-12" />
            <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}
              className="absolute right-1.5 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-full text-muted hover:bg-raised hover:text-ink">
              {show ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </span>
        </Label>
        <div className="flex items-center justify-between gap-3 text-sm">
          <label className="flex cursor-pointer items-center gap-2 font-medium">
            <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} className="size-4 accent-[var(--accent)]" />{t("remember")}
          </label>
          <button type="button" onClick={() => setForgot(true)} className="font-semibold text-accent">{t("forgot")}</button>
        </div>
        {errors.form && <p role="alert" className="rounded-2xl bg-danger/10 px-4 py-3 text-sm font-semibold text-danger">{errors.form}</p>}
        <Button type="submit" block size="lg" loading={busy && !done} disabled={busy} icon={done ? <CircleCheck size={19} /> : <Lock size={17} />}
          className={cx(done && "!bg-ok !opacity-100")}>
          {done ? t("signed_in") : busy ? t("signing_in") : t("sign_in")}
        </Button>
      </motion.form>
      <Modal open={forgot} onClose={() => setForgot(false)} title={t("forgot")}>
        <p className="text-sm text-muted">{t("forgot_body")}</p>
        <Button block className="mt-4" onClick={() => setForgot(false)}>{t("close")}</Button>
      </Modal>
    </div>
  );
}
