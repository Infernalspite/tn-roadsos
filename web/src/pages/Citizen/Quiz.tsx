/* "Where would you take them?" graded by the same rule that picks the hospital in an emergency. */
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Button, Card, cx, Skeleton } from "../../components/common/ui";
import { usePrefs } from "../../context/store";
import { useT, useTitle } from "../../hooks";
import { publicApi } from "../../services/api";
import type { DrillQuestion, DrillResult } from "../../services/types";

export default function Quiz() {
  const t = useT();
  useTitle(t("drill_title"));
  const lang = usePrefs(s => s.lang);
  const [question, setQuestion] = useState<DrillQuestion | null>(null);
  const [result, setResult] = useState<(DrillResult & { chosen: string }) | null>(null);
  const [score, setScore] = useState({ right: 0, n: 0 });
  const [problem, setProblem] = useState("");

  const next = async () => {
    setProblem(""); setResult(null); setQuestion(null);
    try { setQuestion(await publicApi.drill()); } catch (e) { setProblem((e as Error).message); }
  };
  useEffect(() => { void next(); }, []);

  const choose = async (id: string) => {
    if (result || !question) return;
    try {
      const graded = await publicApi.grade(question.key, id);
      setResult({ ...graded, chosen: id });
      setScore(s => ({ right: s.right + (graded.correct ? 1 : 0), n: s.n + 1 }));
    } catch (e) { setProblem((e as Error).message); }
  };

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-extrabold">{t("drill_title")}</h1>
        {score.n > 0 && <span className="rounded-full bg-raised px-3 py-1.5 text-sm font-bold">{t("drill_score", score)}</span>}
      </div>
      {problem && <p role="alert" className="rounded-2xl bg-danger/10 px-4 py-3 text-sm text-danger">{problem} <button type="button" className="font-bold underline" onClick={() => void next()}>Retry</button></p>}
      {!question ? !problem && <><Skeleton className="h-24" /><Skeleton className="h-16" /><Skeleton className="h-16" /></> : (
        <motion.div key={question.key} initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} className="space-y-3">
          <Card className="p-5 font-display text-lg font-bold leading-snug">
            {t("drill_q", { town: (lang === "ta" && question.town_ta) || question.town, case: t("case_" + question.category) })}
          </Card>
          {question.choices.map(c => (
            <motion.button key={c.id} type="button" whileTap={{ scale: 0.98 }} disabled={!!result} onClick={() => void choose(c.id)}
              className={cx("flex w-full items-center justify-between gap-3 rounded-full border px-5 py-4 text-left font-semibold transition-colors",
                result && c.id === result.right_id ? "border-ok bg-ok/12 text-ok"
                  : result && c.id === result.chosen ? "border-danger bg-danger/12 text-danger" : "border-line bg-surface hover:border-accent")}>
              <span>{c.name}</span><span className="shrink-0 text-sm font-medium text-muted">{t("km", { n: c.km })}</span>
            </motion.button>
          ))}
          {result && (
            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
              <p className={cx("rounded-2xl px-4 py-3 font-bold", result.correct ? "bg-ok/12 text-ok" : "bg-danger/10 text-danger")}>
                {result.correct ? t("drill_right") : t("drill_wrong", { name: result.right })}
              </p>
              <p className="text-sm">{t("rule_" + result.category)}</p>
              <p className="text-[13px] text-muted">{t("drill_basis_" + result.basis)}</p>
              <Button block size="lg" onClick={() => void next()}>{t("drill_next")}<ArrowRight size={18} /></Button>
            </motion.div>
          )}
        </motion.div>
      )}
    </div>
  );
}
