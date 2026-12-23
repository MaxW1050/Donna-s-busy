/* The fast headline check. A headline counts only if it names a followed bill, a chamber and a final outcome,
   and is a plain report: nothing still to come, nothing procedural, no opinion. */
import { decode, labelRe } from "./text.js";

const field = (node, name) => {
  const m = node.match(new RegExp(`<${name}(?:\\s[^>]*)?>([\\s\\S]*?)</${name}>`));
  return m ? decode(decode(m[1].replace(/^\s*<!\[CDATA\[|\]\]>\s*$/g, "")).trim()) : "";
};

export function parseFeed(xml) {
  return [...xml.matchAll(/<(item|entry)\b[\s\S]*?<\/\1>/g)].map(([node]) => {
    let title = field(node, "title").replace(/\s+/g, " ").trim();
    const source = field(node, "source");
    if (source && title.endsWith(" - " + source)) title = title.slice(0, -(source.length + 3)).trimEnd();
    const url = field(node, "link") || node.match(/<link[^>]*href="([^"]+)"/)?.[1] || "";
    return { title, url, published: Date.parse(field(node, "pubDate") || field(node, "published") || field(node, "updated")) || 0 };
  }).filter((i) => i.title);
}

/* The same bill matching as scripts/poll_buzz.py: short title or nickname, or a bill number of 100 or more */
export function matcher(bills) {
  return bills.map((b) => ({
    id: b.id,
    names: [(b.title || "").replace(/\s+of\s+(fiscal year\s+)?\d{4}$/i, ""),
      ...(b.names || []).flatMap((n) => n.endsWith(" bill") ? [n, n.replace(/bill$/, "act"), n.replace(/bill$/, "law")] : [n])]
      .filter((n) => n.length >= 8).map((n) => n.toLowerCase()),
    number: Number(b.number.match(/\d+$/)?.[0]) >= 100 ? labelRe(b.number) : null,
  }));
}

const NOT_YET = /\?|\b(expected|set to|may|might|will|would|could|should|poised|plans?|aims?|seeks?|hopes?|wants?|ahead of|before|if|unless|until|to (pass|approve|clear|reject|vote))\b/i;
const PROCEDURAL = /\b(cloture|advances?|advanced|procedural|motion|rule|committee|panel|subcommittee|filibuster|amendments?|takes? up|debates?)\b/i;
const OPINION = /^(opinion|analysis|editorial|op-ed|column|commentary|explainer|fact check)\b|\b(why|how|what)\b|\|\s*opinion\b/i;
const ADVERB = "(?:\\s+(?:Republicans|Democrats|GOP|narrowly|easily|overwhelmingly|finally|unanimously|again|lawmakers))*";
const YES = "(?:passes|passed|pass|approves|approved|approve|clears|cleared|clear)";
const NO = "(?:rejects|rejected|reject|defeats|defeated|defeat|votes? down|voted down|fails? to pass|failed to pass)";
const SAYS = [
  ["rejected", new RegExp(`\\b(House|Senate)\\b${ADVERB}\\s+${NO}\\b`, "i")],
  ["rejected", new RegExp(`\\b(?:fails|failed|defeated|rejected) (?:in|by) (?:the )?(House|Senate)\\b`, "i")],
  ["passed", new RegExp(`\\b(House|Senate)\\b${ADVERB}\\s+${YES}\\b`, "i")],
  ["passed", new RegExp(`\\b(?:passes|clears|passed by|approved by|cleared by) (?:the )?(House|Senate)\\b`, "i")],
];

/* [{bill, chamber: "house"|"senate", outcome: "passed"|"rejected"}] */
export function claims(item, bills) {
  const title = item.title.replace(/\bWhite House\b/gi, "the President");
  if (/\/(opinion|opinions|commentary|editorials?)\//i.test(item.url || "") || OPINION.test(title) || PROCEDURAL.test(title)) return [];
  if (NOT_YET.test(title.replace(/\bfail(s|ed)? to pass\b/gi, "rejects").replace(/\bsends? (it )?to\b/gi, "for"))) return [];
  const said = SAYS.find(([, re]) => re.test(title));  // most headlines stop here, before any bill is looked for
  if (!said) return [];
  const [outcome, re] = said, chamber = title.match(re)[1].toLowerCase(), lower = title.toLowerCase();
  return bills.filter((b) => b.names.some((n) => lower.includes(n)) || b.number?.test(title))
    .map((b) => ({ bill: b.id, chamber, outcome }));
}
