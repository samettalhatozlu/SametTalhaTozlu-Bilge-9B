import { useEffect, useState } from "react";

type Theme = "light" | "dark";
const KEY = "assistant_theme";

const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

function savedTheme(): Theme | null {
  try {
    const saved = localStorage.getItem(KEY);
    return saved === "light" || saved === "dark" ? saved : null;
  } catch {
    return null; // storage may be disabled
  }
}

const systemTheme = (): Theme => (systemDark.matches ? "dark" : "light");

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => savedTheme() ?? systemTheme());

  useEffect(() => {
    const follow = () => !savedTheme() && setTheme(systemTheme());
    systemDark.addEventListener("change", follow);
    return () => systemDark.removeEventListener("change", follow);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#161615" : "#fbfbfa");
  }, [theme]);

  const toggle = () => {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    try {
      localStorage.setItem(KEY, next); // only an explicit choice is stored; otherwise the system theme applies
    } catch {
      // storage may be disabled
    }
  };
  return { theme, toggle };
}
