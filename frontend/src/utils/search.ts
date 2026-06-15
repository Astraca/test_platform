/**
 * Generic frontend fuzzy-filtering utilities.
 *
 * MVP policy: search across already-loaded full lists on the frontend.
 * Server-side keyword params are reserved for later paginated search.
 */

/** Normalise a searchable value: trim and lowercase. */
export function normalizeSearchText(value: string): string {
  return value.trim().toLowerCase();
}

/** True when `value` contains `keyword` (both normalised). */
export function fuzzyIncludes(value: string, keyword: string): boolean {
  return normalizeSearchText(value).includes(normalizeSearchText(keyword));
}

/**
 * Filter `items` by a server-style `keyword`.
 *
 * `getSearchFields` receives each item and returns an array of strings to search.
 * An item is kept when **any** of its field strings passes `fuzzyIncludes`.
 *
 * If `keyword` is empty / blank, all items are returned (no-op).
 */
export function filterByKeyword<T>(
  items: T[],
  keyword: string | undefined | null,
  getSearchFields: (item: T) => string[],
): T[] {
  const k = (keyword ?? "").trim();
  if (!k) return items;
  return items.filter((item) =>
    getSearchFields(item).some((field) => fuzzyIncludes(field, k)),
  );
}
