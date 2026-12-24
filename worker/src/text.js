/* Small helpers shared by the readers. Workers have no XML parser, so the feeds are read with patterns. */
const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
/* A code that names no character is left as written: it must not stop a whole check */
const character = (code, written) => code <= 0x10ffff ? String.fromCodePoint(code) : written;
export const decode = (s) => s.replace(/&(#x?[0-9a-fA-F]+|\w+);/g, (m, e) =>
  e[0] === "#" ? character(e[1] === "x" ? parseInt(e.slice(2), 16) : Number(e.slice(1)), m) : ENTITIES[e] ?? m);

/* "H.J.Res. 223" also matches the Clerk's "H.J. Res. 223", and never "H.R. 112700" for "H.R. 11270" */
export function labelRe(label) {
  const body = label.replace(/\s+/g, "").split(".").map((p) => p.replace(/[^\w]/g, "\\$&")).join("\\.\\s?");
  return new RegExp("(?<![\\w.])" + body.replace(/(\d+)$/, "\\s?$1") + "(?!\\d)", "i");
}

export function dayLabel(iso) {
  return new Date(iso.slice(0, 10) + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

/* The first sentence, cut to fit (the same rule as scripts/poll_live.py) */
export function short(text, limit) {
  text = text.replace(/\s+/g, " ").trim();
  let first = text.split(/(?<=[.;])\s/)[0];
  if (first.length > limit) first = text;
  return first.length <= limit ? first : first.slice(0, limit - 1).trimEnd() + "\u2026";
}
