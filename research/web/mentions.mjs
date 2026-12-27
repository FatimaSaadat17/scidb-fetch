// Match complete names and identifiers, keeping the original text for display.
export function datasetPattern(...names) {
  const terms = [...new Set(names.map((s) => s?.trim()).filter(Boolean))];
  if (!terms.length) return null;
  const alternatives = terms
    .sort((a, b) => b.length - a.length)
    .map((name) =>
      name
        .replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
        .replace(/[‐‑–-]/g, "[-‐‑–]")
        .replace(/\s+/g, "\\s+"),
    );
  return new RegExp(
    `(?<![\\p{L}\\p{N}_])(${alternatives.join("|")})(?![\\p{L}\\p{N}_])`,
    "iu",
  );
}
