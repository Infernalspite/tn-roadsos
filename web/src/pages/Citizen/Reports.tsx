import { ArrowLeft, ChevronRight, ClipboardList, Siren } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Button, Card, Empty, Item, Stagger } from "../../components/common/ui";
import { Tracker } from "../../components/emergency/Tracker";
import { usePrefs, useUi } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { ago } from "../../utils/format";

export default function Reports() {
  const t = useT();
  const { id } = useParams();
  useTitle(id ?? t("your_reports"));
  const reports = usePrefs(s => s.reports), queue = usePrefs(s => s.queue);
  const openSos = useUi(s => s.openSos);
  const chosen = reports.find(r => r.id === id);

  if (id) return (
    <div>
      <Link to="/app/reports" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-ink"><ArrowLeft size={16} />{t("your_reports")}</Link>
      {chosen ? <Tracker key={chosen.token} report={chosen} /> : <Card className="p-6 text-muted">{t("no_reports")}</Card>}
    </div>
  );

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <h1 className="text-2xl font-extrabold">{t("your_reports")}</h1>
      {queue.length > 0 && <p className="rounded-2xl bg-warn/10 px-4 py-3 text-sm font-semibold text-warn">{t("queued")}</p>}
      {reports.length === 0 ? (
        <Card><Empty icon={<ClipboardList size={22} />} title={t("no_reports")}>
          <Button variant="danger" className="mt-2" icon={<Siren size={17} />} onClick={openSos}>{t("sos_open")}</Button>
        </Empty></Card>
      ) : (
        <Stagger className="space-y-2.5">
          {reports.map(r => (
            <Item key={r.token}>
              <Link to={"/app/reports/" + r.id} className="flex items-center gap-3.5 rounded-[20px] border border-line bg-surface p-4 transition-all hover:-translate-y-0.5 hover:border-accent hover:shadow-soft">
                <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-accent/10 text-accent"><ClipboardList size={20} /></span>
                <span className="min-w-0"><span className="block truncate font-semibold">{r.id} · {r.place}</span><span className="text-xs text-muted">{ago(r.t)}</span></span>
                <span className="ml-auto flex shrink-0 items-center text-sm font-semibold text-accent">{t("view")}<ChevronRight size={17} /></span>
              </Link>
            </Item>
          ))}
        </Stagger>
      )}
    </div>
  );
}
