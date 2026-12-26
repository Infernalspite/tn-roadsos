/* The design system: every button, card, badge and field in the product comes from here. */
import { motion, type HTMLMotionProps } from "framer-motion";
import { LoaderCircle } from "lucide-react";
import { forwardRef, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import { useCountUp } from "../../hooks";
import { TONE_VAR, type SemTone } from "../../utils/format";

export const cx = (...names: (string | false | null | undefined)[]) => names.filter(Boolean).join(" ");

const VARIANT = {
  primary: "bg-accent text-accent-ink shadow-soft hover:brightness-110",
  danger: "bg-danger text-white shadow-soft hover:brightness-110",
  dark: "bg-ink text-bg hover:opacity-90",
  soft: "bg-raised text-ink hover:bg-line",
  outline: "border border-line bg-surface text-ink hover:border-accent",
  "outline-danger": "border border-danger/50 bg-surface text-danger hover:bg-danger/8",
  ghost: "text-muted hover:bg-raised hover:text-ink",
};
const SIZE = { sm: "h-9 px-3.5 text-[13px] gap-1.5", md: "h-11 px-5 text-sm gap-2", lg: "h-14 px-7 text-base gap-2.5" };

type ButtonProps = Omit<HTMLMotionProps<"button">, "children"> & {
  variant?: keyof typeof VARIANT; size?: keyof typeof SIZE; loading?: boolean; icon?: ReactNode; children?: ReactNode; block?: boolean;
};

export const buttonClass = (variant: keyof typeof VARIANT = "primary", size: keyof typeof SIZE = "md", block = false) =>
  cx("inline-flex items-center justify-center rounded-full font-semibold transition-[background-color,border-color,filter,opacity,box-shadow] disabled:cursor-not-allowed disabled:opacity-50",
    VARIANT[variant], SIZE[size], block && "w-full");

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant, size, loading, icon, children, block, className, disabled, type = "button", ...rest }, ref) {
  return (
    <motion.button ref={ref} type={type} disabled={disabled || loading} whileHover={disabled ? undefined : { y: -1 }}
      whileTap={disabled ? undefined : { scale: 0.97 }} className={cx(buttonClass(variant, size, block), className)} {...rest}>
      {loading ? <LoaderCircle size={18} className="animate-spin" aria-hidden /> : icon}
      {children}
    </motion.button>
  );
});

export function Card({ children, className, hover, ...rest }: { children: ReactNode; className?: string; hover?: boolean } & HTMLMotionProps<"div">) {
  return (
    <motion.div whileHover={hover ? { y: -3 } : undefined}
      className={cx("rounded-[28px] border border-line bg-surface shadow-soft", hover && "transition-shadow hover:shadow-float", className)} {...rest}>
      {children}
    </motion.div>
  );
}

export function Badge({ tone = "muted", children, dot, className }: { tone?: SemTone; children: ReactNode; dot?: boolean; className?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold", className)}
      style={{ color: TONE_VAR[tone], background: `color-mix(in srgb, ${TONE_VAR[tone]} 12%, transparent)` }}>
      {dot && <Dot tone={tone} />}
      {children}
    </span>
  );
}

export const Dot = ({ tone = "muted", live }: { tone?: SemTone; live?: boolean }) => (
  <span className="relative inline-flex size-2 shrink-0" aria-hidden>
    {live && <span className="absolute inset-0 animate-ping rounded-full opacity-60" style={{ background: TONE_VAR[tone] }} />}
    <span className="relative size-2 rounded-full" style={{ background: TONE_VAR[tone] }} />
  </span>
);

export const DemoTag = ({ children = "Practice data", className }: { children?: ReactNode; className?: string }) => (
  <span className={cx("inline-flex items-center rounded-full border border-dashed border-muted/50 px-2 py-0.5 text-[11px] font-medium text-muted", className)}>
    {children}
  </span>
);

export const Skeleton = ({ className }: { className?: string }) => <div className={cx("skeleton", className)} aria-hidden />;

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-10 text-center">
      <div className="grid size-12 place-items-center rounded-2xl bg-raised text-muted">{icon}</div>
      <p className="font-display font-bold">{title}</p>
      {children && <div className="max-w-sm text-sm text-muted">{children}</div>}
    </div>
  );
}

const field = "w-full rounded-2xl border border-line bg-surface px-4 text-[15px] text-ink placeholder:text-muted/70 transition-colors focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { error?: boolean }>(
  function Input({ className, error, ...rest }, ref) {
    return <input ref={ref} aria-invalid={error || undefined} className={cx(field, "h-12", error && "!border-danger", className)} {...rest} />;
  });

export const Select = ({ className, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) => (
  <select className={cx(field, "h-11 cursor-pointer pr-8", className)} {...rest} />
);

export function Label({ text, children, error, className }: { text: string; children: ReactNode; error?: string; className?: string }) {
  return (
    <label className={cx("block", className)}>
      <span className="mb-1.5 block text-[13px] font-semibold text-muted">{text}</span>
      {children}
      {error && <span role="alert" className="mt-1.5 block text-[13px] font-medium text-danger">{error}</span>}
    </label>
  );
}

export function Segmented<T extends string>({ value, onChange, options, label, id, className }:
  { value: T; onChange: (v: T) => void; options: [T, ReactNode][]; label: string; id: string; className?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className={cx("inline-flex max-w-full gap-1 overflow-x-auto rounded-full bg-raised p-1 [scrollbar-width:none]", className)}>
      {options.map(([key, text]) => (
        <button key={key} type="button" role="radio" aria-checked={value === key} onClick={() => onChange(key)}
          className={cx("relative shrink-0 rounded-full px-3.5 py-2 text-[13px] font-semibold transition-colors", value === key ? "text-ink" : "text-muted hover:text-ink")}>
          {value === key && <motion.span layoutId={"seg-" + id} className="absolute inset-0 rounded-full bg-surface shadow-soft" transition={{ type: "spring", stiffness: 500, damping: 38 }} />}
          <span className="relative flex items-center gap-1.5">{text}</span>
        </button>
      ))}
    </div>
  );
}

export function Stat({ label, value, tone, icon, sub, onClick }:
  { label: string; value: number | string; tone?: SemTone; icon?: ReactNode; sub?: ReactNode; onClick?: () => void }) {
  const counted = useCountUp(typeof value === "number" ? value : 0);
  return (
    <Card hover={!!onClick} onClick={onClick} className={cx("p-4", onClick && "cursor-pointer")}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13px] font-medium text-muted">{label}</span>
        {icon && <span style={{ color: tone ? TONE_VAR[tone] : "var(--muted)" }}>{icon}</span>}
      </div>
      <p className="mt-2 font-display text-[28px] font-extrabold leading-none tabular-nums" style={tone && value ? { color: TONE_VAR[tone] } : undefined}>
        {typeof value === "number" ? counted.toLocaleString("en-IN") : value}
      </p>
      {sub && <p className="mt-1.5 text-xs text-muted">{sub}</p>}
    </Card>
  );
}

/* Page-level entrance: fade and a small slide. Lists inside use Stagger. */
export const Page = ({ children, className }: { children: ReactNode; className?: string }) => (
  <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
    transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }} className={className}>{children}</motion.div>
);
export const Stagger = ({ children, className }: { children: ReactNode; className?: string }) => (
  <motion.div initial="hide" animate="show" variants={{ show: { transition: { staggerChildren: 0.06 } } }} className={className}>{children}</motion.div>
);
export const Item = ({ children, className }: { children: ReactNode; className?: string }) => (
  <motion.div variants={{ hide: { opacity: 0, y: 16 }, show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.22, 1, 0.36, 1] } } }} className={className}>
    {children}
  </motion.div>
);

export const SectionTitle = ({ title, action, sub }: { title: string; action?: ReactNode; sub?: ReactNode }) => (
  <div className="mb-3 flex items-end justify-between gap-3">
    <div>
      <h2 className="text-lg font-bold">{title}</h2>
      {sub && <p className="text-[13px] text-muted">{sub}</p>}
    </div>
    {action}
  </div>
);
