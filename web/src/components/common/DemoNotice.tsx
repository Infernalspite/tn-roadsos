/* On a public address nothing sent here reaches a real responder, so every screen says so. */
import { TriangleAlert } from "lucide-react";
import { useT } from "../../hooks";
import { cx } from "./ui";

const OWN_NETWORK = /^(localhost$|.*\.localhost$|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[::1\]$)/;

export function DemoNotice({ className, quiet }: { className?: string; quiet?: boolean }) {
  const t = useT();
  if (OWN_NETWORK.test(location.hostname)) return null;
  return (
    <p role="note" className={cx("flex items-center justify-center gap-2 text-center font-semibold", quiet ? "text-[11px] text-danger" : "bg-danger px-4 py-2 text-[13px] text-white", className)}>
      <TriangleAlert size={quiet ? 13 : 16} className="shrink-0" />
      <span>{t("public_demo")} <a href="tel:108" className="underline">108</a></span>
    </p>
  );
}
