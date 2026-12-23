import { type Locale, isLocale, locales } from "@/i18n/locales";

export interface PostLocation {
  lang: Locale;
  slug: string;
}

export interface TranslatablePost extends PostLocation {
  // The original's language; unset on the original itself
  translatedFrom?: Locale;
}

export class TranslationSourceError extends Error {
  override name = "TranslationSourceError";
}

export interface Neighbors<T> {
  newer?: T;
  older?: T;
}

const neighborOffset = 1;
const firstIndex = 0;

/** Posts live at `<lang>/<slug>` inside the collection folder. */
export function parsePostId(id: string): PostLocation {
  const [lang, slug, ...rest] = id.split("/");
  if (!isLocale(lang) || !slug || rest.length) {
    throw new Error(
      `Post "${id}" must be at <lang>/<slug>, with <lang> one of: ${locales.join(", ")}`
    );
  }
  return { lang, slug };
}

export function findTranslations(
  all: readonly PostLocation[],
  post: PostLocation
): Partial<Record<Locale, string>> {
  return Object.fromEntries(
    all
      .filter((other) => other.slug === post.slug && other.lang !== post.lang)
      .map((other) => [other.lang, other.slug])
  );
}

/**
 * Rejects a translation whose original is missing, is the post itself, or is
 * a translation too, since the page links to the original.
 */
export function checkTranslationSources(
  all: readonly TranslatablePost[]
): void {
  for (const { lang, slug, translatedFrom } of all) {
    if (translatedFrom) {
      const label = `Post "${lang}/${slug}" has translatedFrom: ${translatedFrom}`;
      if (translatedFrom === lang) {
        throw new TranslationSourceError(`${label}, which is its own language`);
      }
      const original = all.find(
        (other) => other.slug === slug && other.lang === translatedFrom
      );
      if (!original) {
        throw new TranslationSourceError(
          `${label}, but "${translatedFrom}/${slug}" doesn't exist or is a draft`
        );
      }
      if (original.translatedFrom) {
        throw new TranslationSourceError(
          `${label}, but that post is itself translated from ${original.translatedFrom}`
        );
      }
    }
  }
}

export function adjacent<T>(
  sortedNewestFirst: readonly T[],
  index: number
): Neighbors<T> {
  const neighbors: Neighbors<T> = {};
  if (index > firstIndex) {
    neighbors.newer = sortedNewestFirst[index - neighborOffset];
  }
  if (index + neighborOffset < sortedNewestFirst.length) {
    neighbors.older = sortedNewestFirst[index + neighborOffset];
  }
  return neighbors;
}
