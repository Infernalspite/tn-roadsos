/* Emergency numbers, first aid, family contacts and the optional phone profile. Works offline. */
import { HeartPulse, Phone, ShieldCheck, Smartphone, Trophy, WifiOff } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Button, buttonClass, Card, DemoTag, Input, Item, Stagger } from "../../components/common/ui";
import { usePrefs } from "../../context/store";
import { useT, useTitle } from "../../hooks";

const NUMBERS = ["108", "112", "100", "101", "1033"];

export default function Help() {
  const t = useT();
  useTitle(t("help"));
  const family = usePrefs(s => s.family), set = usePrefs(s => s.set);
  return (
    <div className="space-y-6">
      <section>
        <h1 className="mb-3 text-2xl font-extrabold">{t("contacts")}</h1>
        <Stagger className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {NUMBERS.map((n, i) => (
            <Item key={n}>
              <a href={"tel:" + n} className="group flex h-full flex-col gap-1 rounded-[20px] border border-line bg-surface p-4 transition-all hover:-translate-y-0.5 hover:border-danger hover:shadow-soft">
                <span className="flex items-center justify-between">
                  <span className={"font-display text-3xl font-extrabold tabular-nums " + (i < 2 ? "text-danger" : "")}>{n}</span>
                  <Phone size={18} className="text-muted group-hover:text-danger" />
                </span>
                <span className="text-[13px] text-muted">{t("n" + n)}</span>
              </a>
            </Item>
          ))}
        </Stagger>
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-lg font-bold"><HeartPulse size={20} className="text-danger" />{t("first_aid")}</h2>
          <ol className="space-y-3">
            {["aid1", "aid2", "aid3", "aid4"].map((k, i) => (
              <li key={k} className="flex gap-3 text-[15px]"><span className="grid size-6 shrink-0 place-items-center rounded-full bg-raised text-xs font-bold">{i + 1}</span>{t(k)}</li>
            ))}
          </ol>
          <p className="mt-4 text-[13px] text-muted">{t("aid_source")}</p>
        </Card>

        <div className="space-y-4">
          <Card className="p-5">
            <p className="font-semibold">{t("nk48")}</p>
            <p className="mt-1 flex gap-2 text-sm text-muted"><ShieldCheck size={18} className="shrink-0 text-ok" />{t("rights")}</p>
          </Card>
          <Card className="p-5">
            <h2 className="mb-1 text-lg font-bold">{t("family_numbers")}</h2>
            <p className="mb-3 text-[13px] text-muted">{t("family_hint")}</p>
            <Input inputMode="tel" value={family} onChange={e => set({ family: e.target.value })} placeholder="98xxxxxxxx, 94xxxxxxxx" aria-label={t("family_numbers")} />
          </Card>
          <Profile />
          <Card className="flex gap-3 p-5"><WifiOff size={20} className="shrink-0 text-muted" /><p className="text-sm text-muted"><b className="block text-ink">{t("offline_title")}</b>{t("offline_body")}</p></Card>
          <Link to="/app/quiz" className={buttonClass("outline", "lg", true)}><Trophy size={18} />{t("drill_title")}</Link>
        </div>
      </div>
    </div>
  );
}

/* A demonstration of phone sign-in. No message is sent and nothing leaves this device. */
function Profile() {
  const t = useT();
  const phone = usePrefs(s => s.phone), set = usePrefs(s => s.set);
  const [number, setNumber] = useState("");
  const [code, setCode] = useState("");
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");

  return (
    <Card className="p-5">
      <div className="mb-1 flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-lg font-bold"><Smartphone size={19} />{t("profile")}</h2>
        <DemoTag>{t("demo_otp")}</DemoTag>
      </div>
      {phone ? (
        <div className="space-y-2">
          <p className="text-sm">{phone.replace(/\d(?=\d{3})/g, "•")} · <span className="text-muted">{t("otp_done")}</span></p>
          <Button variant="soft" size="sm" onClick={() => set({ phone: "" })}>{t("sign_out")}</Button>
        </div>
      ) : (
        <form className="space-y-2.5" noValidate onSubmit={e => {
          e.preventDefault(); setError("");
          if (!code) {
            if (!/^[6-9]\d{9}$/.test(number)) return setError(t("otp_bad_phone"));
            setCode(String(100000 + Math.floor(Math.random() * 900000)));
          } else if (typed === code) { set({ phone: number }); setCode(""); setTyped(""); setNumber(""); }
          else setError(t("otp_bad"));
        }}>
          <p className="text-[13px] text-muted">{t("otp_title")}</p>
          {!code ? <Input inputMode="numeric" maxLength={10} value={number} onChange={e => setNumber(e.target.value.replace(/\D/g, ""))} placeholder={t("otp_phone")} aria-label={t("otp_phone")} error={!!error} />
            : <>
              <p className="rounded-2xl bg-accent/10 px-4 py-2.5 text-sm font-semibold text-accent">{t("otp_demo", { code })}</p>
              <Input inputMode="numeric" maxLength={6} value={typed} onChange={e => setTyped(e.target.value.replace(/\D/g, ""))} placeholder={t("otp_code")} aria-label={t("otp_code")} error={!!error} />
            </>}
          {error && <p role="alert" className="text-[13px] font-medium text-danger">{error}</p>}
          <Button type="submit" block>{code ? t("otp_verify") : t("otp_send")}</Button>
        </form>
      )}
    </Card>
  );
}
