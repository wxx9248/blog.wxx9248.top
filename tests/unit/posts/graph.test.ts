import {
  adjacent,
  checkTranslationSources,
  findTranslations,
  parsePostId
} from "@/lib/posts/graph";
import { describe, expect, it } from "vitest";

describe("parsePostId", () => {
  it("splits a collection id into language and slug", () => {
    expect(parsePostId("zh/sample-post")).toEqual({
      lang: "zh",
      slug: "sample-post"
    });
  });

  it("rejects an unknown language folder", () => {
    expect(() => parsePostId("jp/x")).toThrow(/jp/u);
  });

  it("rejects nested folders", () => {
    expect(() => parsePostId("zh/a/b")).toThrow(/zh\/a\/b/u);
  });
});

describe("findTranslations", () => {
  const all = [
    { lang: "zh", slug: "modulo" },
    { lang: "en", slug: "modulo" },
    { lang: "ja", slug: "other" }
  ] as const;

  it("finds other languages with the same slug", () => {
    expect(findTranslations(all, { lang: "zh", slug: "modulo" })).toEqual({
      en: "modulo"
    });
  });

  it("returns nothing for a post without translations", () => {
    expect(findTranslations(all, { lang: "ja", slug: "other" })).toEqual({});
  });
});

describe("checkTranslationSources", () => {
  const original = { lang: "zh", slug: "modulo" } as const;

  it("accepts translations of an original", () => {
    expect(() =>
      checkTranslationSources([
        original,
        { lang: "en", slug: "modulo", translatedFrom: "zh" },
        { lang: "ja", slug: "modulo", translatedFrom: "zh" }
      ])
    ).not.toThrow();
  });

  it("rejects a post translated from its own language", () => {
    expect(() =>
      checkTranslationSources([{ ...original, translatedFrom: "zh" }])
    ).toThrow(/own language/u);
  });

  it("rejects a missing original", () => {
    expect(() =>
      checkTranslationSources([
        { lang: "zh", slug: "other" },
        { lang: "en", slug: "modulo", translatedFrom: "zh" }
      ])
    ).toThrow(/"zh\/modulo" doesn't exist/u);
  });

  it("rejects a translation of a translation", () => {
    expect(() =>
      checkTranslationSources([
        original,
        { lang: "en", slug: "modulo", translatedFrom: "zh" },
        { lang: "ja", slug: "modulo", translatedFrom: "en" }
      ])
    ).toThrow(/itself translated from zh/u);
  });
});

describe("adjacent", () => {
  const newestFirst = ["c", "b", "a"];

  it("has only an older post at the newest position", () => {
    expect(adjacent(newestFirst, 0)).toEqual({ older: "b" });
  });

  it("has both neighbors in the middle", () => {
    expect(adjacent(newestFirst, 1)).toEqual({ newer: "c", older: "a" });
  });

  it("has only a newer post at the oldest position", () => {
    expect(adjacent(newestFirst, 2)).toEqual({ newer: "b" });
  });
});
