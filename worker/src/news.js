/* The fast headline check. A headline counts only if it names a followed bill and either a chamber and a final outcome
   or a presidential signing or veto, and is a plain report: nothing still to come, no opinion, and for a chamber vote
   nothing procedural. */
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

const NOT_YET = /\?|\b(expected|set to|may|might|will|would|could|should|poised|plans?|aims?|seeks?|hopes?|wants?|ahead of|before|if|unless|until|to (pass|approve|clear|reject|vote|sign|veto))\b/i;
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

/* A signing or veto counts only when its object is the bill itself, so the verb must lead straight to the bill's name
   ("signs order ... under farm bill" does not), or the name straight to "signed into law", "vetoed by Trump". */
const WHO = "(?:Trump|President|White House)";
const FILLER = "(?:(?:the|a|an|his|new|bipartisan|sweeping|massive|huge|major|annual|long-awaited|long-delayed|GOP|Republican|House|Senate|\\$[\\d.,]+(?:\\s?(?:trillion|billion|million|[TBM])\\b)?)\\s+){0,4}";
const SIGNS = new RegExp(`\\b${WHO}\\s+(?:has\\s+)?(signs|signed|vetoes|vetoed)\\s+(?:into law\\s+)?${FILLER}['"\u2018\u201c]?$`, "i");
const SIGNED = new RegExp(`^['"\u2019\u201d]?\\s+(?:(?:is|was|has been)\\s+)?(?:(signed) into law(?!\\s+by\\s+(?!(?:the )?(?:President|Trump|White House)))|(signed|vetoed) by (?:the )?(?:President(?! of)|Trump|White House))\\b`, "i");
const ANOTHER = /^['"\u2019\u201d]?[\s-]+(order|memo|memorandum|proclamation|directive|extension|implementation|aid|relief)\b/i;

function presidential(title, bill) {
  const lower = title.toLowerCase(), mentions = [];
  for (const name of bill.names) {
    for (let i = lower.indexOf(name); i >= 0; i = lower.indexOf(name, i + 1)) mentions.push([i, i + name.length]);
  }
  const numbered = bill.number && title.match(bill.number);
  if (numbered) mentions.push([numbered.index, numbered.index + numbered[0].length]);
  for (const [from, to] of mentions) {
    const after = title.slice(to);
    if (ANOTHER.test(after)) continue;
    const verb = title.slice(0, from).match(SIGNS)?.[1] || after.match(SIGNED)?.slice(1).find(Boolean);
    if (verb) return verb.toLowerCase().startsWith("veto") ? "vetoed" : "signed";
  }
  return "";
}

/* How a headline says the vote went: a count such as "62-33", "by voice vote" or "by unanimous consent". Anything that
   could be something else (a date, a sum, "9-11") or two different things is left out. */
const COUNT = /(?<![\d$.,-])\b(\d{1,3})\s*(?:-|\u2013|\bto\b)\s*(\d{1,3})(?![\d-]|[.,]\d)/gi;
const SEATS = { house: [218, 435], senate: [51, 101] };  // the fewest and most votes a passage count can add up to
function howVoted(title, chamber, outcome) {
  const [least, most] = SEATS[chamber];
  const said = [...title.matchAll(COUNT)].map(([, yes, no]) => [Number(yes), Number(no)])
    .filter(([yes, no]) => yes + no >= least && yes + no <= most && (outcome !== "passed" || yes >= no))
    .map(([yes, no]) => yes + "-" + no);
  if (/\bvoice vote\b|\bby (a )?voice\b/i.test(title)) said.push("by voice vote");
  if (/\bunanimous consent\b/i.test(title)) said.push("by unanimous consent");
  return said.length === 1 ? said[0] : undefined;
}

/* [{bill, chamber: "house"|"senate", outcome: "passed"|"rejected", how?}], or {chamber: "president", outcome: "signed"|"vetoed"} */
export function claims(item, bills) {
  const title = item.title.replace(/\bWhite House\b/gi, "the President");
  if (/\/(opinion|opinions|commentary|editorials?)\//i.test(item.url || "") || OPINION.test(title)) return [];
  if (NOT_YET.test(title.replace(/\bfail(s|ed)? to pass\b/gi, "rejects").replace(/\bsends? (it )?to\b/gi, "for"))) return [];
  const found = [];
  if (/\b(signs|signed|vetoes|vetoed)\b/i.test(item.title)) {
    for (const b of bills) {
      const outcome = presidential(item.title, b);  // as written, so "White House" is still one of the names for him
      if (outcome) found.push({ bill: b.id, chamber: "president", outcome });
    }
  }
  const said = !PROCEDURAL.test(title) && SAYS.find(([, re]) => re.test(title));  // most headlines stop here, before any bill is looked for
  if (!said) return found;
  const [outcome, re] = said, chamber = title.match(re)[1].toLowerCase(), lower = title.toLowerCase();
  const how = howVoted(title, chamber, outcome);
  return found.concat(bills.filter((b) => b.names.some((n) => lower.includes(n)) || b.number?.test(title))
    .map((b) => ({ bill: b.id, chamber, outcome, ...(how && { how }) })));
}
