/* One hue per chart, thin bars, hairline grid, a tooltip, and a table behind every picture. */
import { Table2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, cx } from "../common/ui";

export interface Datum { label: string; value: number; colour?: string }

const axis = { tick: { fill: "var(--muted)", fontSize: 11 }, tickLine: false, axisLine: { stroke: "var(--line)" } } as const;

function Tip({ active, payload, label, unit }: { active?: boolean; payload?: { value: number }[]; label?: string; unit: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-line bg-surface px-3 py-2 text-xs shadow-float">
      <p className="text-muted">{label}</p>
      <p className="font-display text-base font-extrabold tabular-nums">{payload[0].value} <span className="text-xs font-medium text-muted">{unit}</span></p>
    </div>
  );
}

export function ChartCard({ title, sub, data, unit, children, empty, className }:
  { title: string; sub?: string; data: Datum[]; unit: string; children: ReactNode; empty?: string; className?: string }) {
  const [table, setTable] = useState(false);
  return (
    <Card className={cx("p-4", className)}>
      <div className="mb-3 flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="font-bold">{title}</h2>
          {sub && <p className="text-[13px] text-muted">{sub}</p>}
        </div>
        {!empty && (
          <button type="button" onClick={() => setTable(!table)} aria-pressed={table} aria-label={`Show ${title} as a table`}
            className={cx("grid size-9 shrink-0 place-items-center rounded-full hover:bg-raised", table ? "bg-raised text-accent" : "text-muted")}><Table2 size={16} /></button>
        )}
      </div>
      {empty ? <p className="grid h-56 place-items-center px-6 text-center text-sm text-muted">{empty}</p> : table ? (
        <div className="h-56 overflow-y-auto">
          <table className="w-full text-sm">
            <tbody>{data.map((d, i) => <tr key={i} className="border-b border-line last:border-0"><td className="py-1.5">{d.label}</td><td className="py-1.5 text-right font-semibold tabular-nums">{d.value} {unit}</td></tr>)}</tbody>
          </table>
        </div>
      ) : children}
    </Card>
  );
}

export function Columns({ data, unit, label, every }: { data: Datum[]; unit: string; label: string; every?: number }) {
  return (
    <div className="h-56" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 6, right: 4, bottom: 0, left: -24 }} barCategoryGap={2}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="label" {...axis} interval={every ?? "preserveStartEnd"} minTickGap={8} />
          <YAxis allowDecimals={false} {...axis} axisLine={false} />
          <Tooltip cursor={{ fill: "var(--raised)" }} content={<Tip unit={unit} />} />
          <Bar dataKey="value" fill="var(--accent)" radius={[4, 4, 0, 0]} maxBarSize={24} animationDuration={600} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Rows({ data, unit, label }: { data: Datum[]; unit: string; label: string }) {
  return (
    <div style={{ height: Math.max(140, data.length * 30 + 16) }} role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 36, bottom: 0, left: 0 }}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="label" width={112} {...axis} axisLine={false} />
          <Tooltip cursor={{ fill: "var(--raised)" }} content={<Tip unit={unit} />} />
          <Bar dataKey="value" fill="var(--accent)" radius={[0, 4, 4, 0]} barSize={16} animationDuration={600}>
            {data.map((d, i) => <Cell key={i} fill={d.colour ?? "var(--accent)"} />)}
            <LabelList dataKey="value" position="right" fill="var(--ink)" fontSize={12} fontWeight={700} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Trend({ data, unit, label }: { data: Datum[]; unit: string; label: string }) {
  return (
    <div className="h-56" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 10, bottom: 0, left: -24 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="label" {...axis} minTickGap={24} />
          <YAxis {...axis} axisLine={false} />
          <Tooltip cursor={{ stroke: "var(--muted)", strokeWidth: 1 }} content={<Tip unit={unit} />} />
          <Line dataKey="value" stroke="var(--accent)" strokeWidth={2} dot={{ r: 4, fill: "var(--accent)", stroke: "var(--surface)", strokeWidth: 2 }} activeDot={{ r: 6 }} animationDuration={700} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
