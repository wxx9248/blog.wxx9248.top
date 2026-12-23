import { defineEcConfig } from "astro-expressive-code";

// Not in astro.config.ts: <Code> can't load options that contain a function
export default defineEcConfig({
  styleOverrides: {
    borderColor: "var(--color-border-default)",
    codeFontFamily: "var(--font-mono)",
    uiFontFamily: "var(--font-mono)"
  },
  themeCssSelector: (theme) => `[data-theme='${theme.type}']`,
  themes: ["github-dark", "github-light"],
  useDarkModeMediaQuery: true
});
