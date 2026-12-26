/* Light and dark. Follows the device until the person chooses, then remembers. */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { flushSync } from "react-dom";

type Theme = "light" | "dark";
const ThemeContext = createContext<{ theme: Theme; toggle: (from?: { x: number; y: number }) => void }>({ theme: "light", toggle: () => {} });
export const useTheme = () => useContext(ThemeContext);

const saved = (): Theme | null => {
  try { const t = localStorage.getItem("rs.theme"); return t === "light" || t === "dark" ? t : null; } catch { return null; }
};

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => saved() ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#101c27" : "#f5f7f8");
  }, [theme]);

  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme: dark)");
    const follow = () => { if (!saved()) setTheme(media.matches ? "dark" : "light"); };
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, []);

  const toggle = useCallback((from?: { x: number; y: number }) => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("rs.theme", next); } catch { /* blocked */ }
    const apply = () => { flushSync(() => setTheme(next)); document.documentElement.classList.toggle("dark", next === "dark"); };
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const start = (document as Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } }).startViewTransition;
    if (!start || calm || !from) {
      document.documentElement.classList.add("theme-fade");
      apply();
      setTimeout(() => document.documentElement.classList.remove("theme-fade"), 400);
      return;
    }
    // The new theme opens as a circle from the button that was pressed.
    const radius = Math.hypot(Math.max(from.x, innerWidth - from.x), Math.max(from.y, innerHeight - from.y));
    start.call(document, apply).ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${from.x}px ${from.y}px)`, `circle(${radius}px at ${from.x}px ${from.y}px)`] },
        { duration: 520, easing: "cubic-bezier(0.4, 0, 0.2, 1)", pseudoElement: "::view-transition-new(root)" },
      );
    }).catch(() => {});
  }, [theme]);

  return <ThemeContext.Provider value={{ theme, toggle }}>{children}</ThemeContext.Provider>;
}
