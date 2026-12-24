import { expect, test } from "vitest";
import { createRequire } from "node:module";

const packageFile = "katex/package.json";

/*
 * The stylesheet comes from the site's own KaTeX and the markup from the one
 * rehype-katex uses. Class names differ between versions, so formulas lose
 * bars, slashes and small subscripts when the two aren't the same.
 */
test("rehype-katex writes markup for the KaTeX stylesheet the site loads", () => {
  const site = createRequire(import.meta.url);
  const plugin = createRequire(site.resolve("rehype-katex"));
  expect(plugin.resolve(packageFile)).toBe(site.resolve(packageFile));
});
