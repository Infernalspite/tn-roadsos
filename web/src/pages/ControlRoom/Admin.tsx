/* Logins, the record of who did what, and clearing practice cases. State controller only. */
import { RotateCcw, UserPlus } from "lucide-react";
import { useState } from "react";
import { Navigate } from "react-router-dom";
import { Modal } from "../../components/common/Modal";
import { Button, Card, Input, Label, Select } from "../../components/common/ui";
import { useControl } from "../../context/control";
import { useReference } from "../../context/reference";
import { useNotices } from "../../context/store";
import { usePoll } from "../../hooks";
import { staffApi } from "../../services/api";

export default function Admin() {
  const { state } = useControl();
  if (state.user.role !== "state") return <Navigate replace to="/control" />;
  return <Panel />;
}

function Panel() {
  const { run } = useControl();
  const { data: users, refresh } = usePoll(staffApi.users, 0);
  const { data: log } = usePoll(staffApi.audit, 8000);
  const places = useReference(s => s.places), districts = useReference(s => s.districts);
  const hospital = (id: string) => places.find(p => p.id === id)?.name ?? id;
  const [form, setForm] = useState({ username: "", password: "", role: "dispatcher", district: "", hospital_id: "" });
  const [find, setFind] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [clearing, setClearing] = useState(false);
  const words = find.trim().toLowerCase();
  const matches = words ? places.filter(p => p.kind === "hospital" && p.name.toLowerCase().includes(words)).slice(0, 8) : [];

  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setError("");
    if (form.role === "district" && !form.district) return setError("Choose the district");
    if (form.role === "hospital" && !form.hospital_id) return setError("Choose the hospital");
    setBusy(true);
    try {
      await staffApi.createUser(form);
      useNotices.getState().push({ tone: "good", title: "Login created for " + form.username });
      setForm({ ...form, username: "", password: "" }); setFind("");
      await refresh();
    } catch (err) { setError((err as Error).message); }
    setBusy(false);
  };

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-extrabold">Admin</h1>
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[22rem_minmax(0,1fr)]">
        <Card className="p-5">
          <h2 className="mb-3 flex items-center gap-2 font-bold"><UserPlus size={18} />New login</h2>
          <form onSubmit={create} className="space-y-3">
            <Label text="Username"><Input required value={form.username} autoComplete="off" onChange={e => setForm({ ...form, username: e.target.value })} /></Label>
            <Label text="Password (at least 8 characters)"><Input required minLength={8} type="password" autoComplete="new-password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} /></Label>
            <Label text="Role">
              <Select value={form.role} onChange={e => setForm({ ...form, role: e.target.value, district: "", hospital_id: "" })}>
                <option value="dispatcher">Dispatcher</option><option value="district">District controller</option>
                <option value="state">State controller</option><option value="hospital">Hospital desk</option>
              </Select>
            </Label>
            {form.role === "district" && (
              <Label text="District">
                <Select value={form.district} onChange={e => setForm({ ...form, district: e.target.value })}>
                  <option value="">Choose…</option>{districts.map(d => <option key={d.name}>{d.name}</option>)}
                </Select>
              </Label>
            )}
            {form.role === "hospital" && (
              <div>
                <Label text="Hospital"><Input value={find} placeholder="Type part of the name" onChange={e => { setFind(e.target.value); setForm({ ...form, hospital_id: "" }); }} /></Label>
                {form.hospital_id ? <p className="mt-1.5 text-[13px] font-semibold text-ok">Chosen: {hospital(form.hospital_id)}</p> : (
                  <ul className="mt-1">
                    {matches.map(p => <li key={p.id}><button type="button" className="w-full rounded-lg px-2 py-1.5 text-left text-[13px] hover:bg-raised" onClick={() => { setForm({ ...form, hospital_id: p.id }); setFind(p.name); }}>{p.name} <span className="text-muted">{p.district}</span></button></li>)}
                  </ul>
                )}
              </div>
            )}
            {error && <p role="alert" className="text-sm font-semibold text-danger">{error}</p>}
            <Button type="submit" block loading={busy}>Create login</Button>
          </form>
        </Card>

        <div className="space-y-5">
          <Card>
            <h2 className="px-4 pt-3.5 font-bold">Logins</h2>
            <ul className="divide-y divide-line p-2">
              {(users ?? []).map(u => (
                <li key={u.username} className="flex flex-wrap gap-3 px-2.5 py-2 text-sm"><b className="min-w-32">{u.username}</b><span className="capitalize text-muted">{u.role}</span><span className="text-muted">{u.district || (u.hospital_id ? hospital(u.hospital_id) : "")}</span></li>
              ))}
            </ul>
          </Card>
          <Card>
            <h2 className="px-4 pt-3.5 font-bold">Who did what</h2>
            <div className="max-h-80 overflow-auto p-2">
              <table className="w-full min-w-[32rem] text-left text-[13px]">
                <tbody>
                  {(log ?? []).map(a => (
                    <tr key={a.n} className="border-b border-line last:border-0">
                      <td className="whitespace-nowrap px-2.5 py-1.5 tabular-nums text-muted">{new Date(a.time * 1000).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</td>
                      <td className="px-2 font-semibold">{a.username}</td><td className="px-2">{a.action}</td><td className="px-2 text-muted">{a.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <Card className="flex flex-wrap items-center gap-3 border-danger/30 p-5">
            <p className="min-w-0 flex-1 text-sm"><b className="block">Start over</b><span className="text-muted">Removes every incident, clip and recording on this server. Logins and hospital checks stay.</span></p>
            <Button variant="outline-danger" icon={<RotateCcw size={16} />} onClick={() => setClearing(true)}>Clear all incidents</Button>
          </Card>
        </div>
      </div>
      <Modal open={clearing} onClose={() => setClearing(false)} title="Clear all incidents?">
        <p className="text-sm">Every incident, camera clip and recording on this server is removed. This cannot be undone.</p>
        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <Button variant="soft" onClick={() => setClearing(false)}>Keep them</Button>
          <Button variant="danger" onClick={async () => { setClearing(false); await run(staffApi.reset, "All incidents cleared"); }}>Clear</Button>
        </div>
      </Modal>
    </div>
  );
}
