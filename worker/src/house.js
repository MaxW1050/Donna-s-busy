/* The House Clerk's floor record: which votes are ordered or under way, when the next result should be in,
   and which followed bills have just passed or failed. */
import { decode, labelRe, short, dayLabel } from "./text.js";

const ZONE = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "longOffset" });
const offsetAt = (ms) => ZONE.format(ms).match(/GMT([+-]\d\d:\d\d)/)?.[1] || "+00:00";
const isoLocal = (s) => `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}T${s.slice(9, 14)}:${s.slice(15, 17) || "00"}`;
/* "20261216T23:12:12" (Washington time) -> "2026-12-16T23:12:12-05:00" */
export const easternIso = (s) => isoLocal(s) + offsetAt(Date.parse(isoLocal(s) + "-05:00"));
export const eastern = (s) => Date.parse(easternIso(s));

const NOISE = /received a message|referred to|laid on the table/i;
const ORDERED = /Yeas and Nays were demanded and ordered|recorded vote was (demanded|ordered)|further proceedings .{0,60}postponed|postponed further proceedings/i;
const UNFINISHED = /^(Considered as unfinished business|UNFINISHED BUSINESS)/i;
const PASSAGE = /^On (passage\b|motion to suspend the rules and (pass|agree)|motion that the House suspend the rules and agree to the Senate amendments?(?! with))/i;
const QUIET = 20 * 60e3;  // a vote series with nothing new for this long is over
const GAP = 5 * 60e3;

function outcome(desc, at, chamberName = "House") {
  if (!PASSAGE.test(desc)) return null;
  const passed = !/\b(Failed|Not agreed)\b/i.test(desc);
  const suspension = /suspend the rules/i.test(desc);
  const tally = desc.match(/(\d+) - (\d+)/);
  const votes = tally ? ` ${tally[1]}-${tally[2]}` : "";
  const what = passed ? `passed${votes}` : suspension ? `fell short of two thirds,${votes}` : `rejected${votes}`;
  return { passed, final: passed || !suspension, note: `${chamberName} ${what}, ${dayLabel(new Date(at - 5 * 3600e3).toISOString())}` };
}

function median(list) {
  const sorted = list.slice().sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

/* xml: one legislative day. ids: [[bill id, "H.R. 1144"]] for the followed bills. now: milliseconds. */
export function parseHouse(xml, ids, now) {
  const followed = ids.map(([id, label]) => [id, labelRe(label)]);
  const idOf = (item) => followed.find(([, re]) => re.test(item))?.[0];
  const entries = [...xml.matchAll(/<floor_action\b[\s\S]*?<\/floor_action>/g)].map(([a]) => {
    const stamp = a.match(/for-search="(\d{8}T[\d:]+)"/)?.[1];
    const desc = a.match(/<action_description>([\s\S]*?)<\/action_description>/)?.[1] || "";
    return {
      at: stamp ? eastern(stamp) : 0, stamp,
      item: decode(a.match(/<action_item>([\s\S]*?)<\/action_item>/)?.[1] || "").trim(),
      desc: decode(desc.replace(/<[^>]+>/g, "")).replace(/\s+/g, " ").trim(),
    };
  }).filter((e) => e.stamp).sort((a, b) => a.at - b.at);

  const open = new Map();  // item -> {since, state}
  const results = {}, notes = {}, rolls = [];
  let lastActivity = 0, onTheFloor = "";
  for (const e of entries) {
    const unfinished = UNFINISHED.test(e.desc), result = outcome(e.desc, e.at), roll = /\(Roll no\./i.test(e.desc);
    if (ORDERED.test(e.desc) && e.item) open.set(e.item, { since: e.at, state: "ordered" });
    if (unfinished) {
      lastActivity = e.at;
      onTheFloor = e.item;
      if (open.has(e.item)) open.get(e.item).state = "underway";
      else if (e.item) open.set(e.item, { since: e.at, state: "underway" });
    }
    if (roll) { rolls.push(e.at); lastActivity = e.at; }
    if (result || (roll && e.item)) {
      open.delete(e.item);
      if (e.item === onTheFloor) onTheFloor = "";
    }
    const id = result && idOf(e.item);
    if (id) results[id] = { chamber: "House", ...result, at: easternIso(e.stamp) };
    if (!NOISE.test(e.desc)) {
      for (const [bid, re] of followed) {
        if (re.test(e.desc) || re.test(e.item)) {
          notes[bid] = { chamber: "House", note: `${short(e.desc, 56).replace(/\.+$/, "")}, ${dayLabel(isoLocal(e.stamp))}`, at: isoLocal(e.stamp).slice(0, 16) };
        }
      }
    }
  }

  const series = lastActivity > 0 && now - lastActivity <= QUIET && (open.size > 0 || onTheFloor !== "");
  let dueAt = 0;
  if (series) {
    const gaps = [];
    for (let i = rolls.length - 1; i > 0 && rolls[i] - rolls[i - 1] <= QUIET; i--) gaps.push(rolls[i] - rolls[i - 1]);
    dueAt = lastActivity + (gaps.length ? median(gaps) : GAP);
  }
  const votes = [];
  for (const [item, v] of open) {
    const bill = idOf(item);
    if (bill) votes.push({ bill, chamber: "House", ...v });
  }
  const next = xml.match(/next-legislative-day-convenes="(\d{8}T\d\d:\d\d)"/)?.[1];
  return {
    votes, pending: open.size, series, dueAt, results, notes, last: entries.at(-1)?.at || 0,
    finished: /<legislative_day_finished\b/.test(xml),
    next: next ? easternIso(next) : "",
  };
}
