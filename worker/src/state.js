/* What the watcher remembers between checks, how soon to check again, and the live file it writes. */
import { matcher, claims } from "./news.js";

const HOUR = 3600e3, DAY = 24 * HOUR;
const FRESH_MS = 3 * HOUR;  // how long a report keeps open pages checking often
const SESSION_MS = 12 * HOUR;
const KEEP_MS = 3 * DAY;
const STAGES = ["introduced", "committee", "first", "second", "law"];
const OUTLETS = { "Associated Press": "AP", "The Guardian US Politics": "The Guardian" };
const outlet = (feed) => OUTLETS[feed] || feed.replace(/ (Politics|Congress)$/, "");
const iso = (ms) => new Date(ms).toISOString().slice(0, 19) + "Z";

export const congressOn = (ms) => Math.floor((new Date(ms - 3.5 * 86400e3).getUTCFullYear() - 1789) / 2) + 1;  // a new one sits from Jan 3

export const empty = () => ({ house: null, senate: null, windows: {}, reports: {}, official: {} });

const houseSitting = (h, now) => !!h && ((!h.finished && now - h.last < 20 * HOUR) ||
  (!!h.next && now >= Date.parse(h.next) && now - Date.parse(h.next) < SESSION_MS));
const senateSitting = (s, now) => !!s?.next && now >= Date.parse(s.next) && now - Date.parse(s.next) < SESSION_MS;
/* The Senate's feeds show no ordered votes: a followed bill is "up" when it had Senate action since yesterday */
function senateUp(s, now) {
  if (!senateSitting(s, now)) return [];
  const since = new Date(now - DAY - 5 * HOUR).toISOString().slice(0, 10);
  return Object.entries(s.notes || {}).filter(([, n]) => n.at.slice(0, 10) >= since).map(([id]) => id);
}
/* ...and still waits for its result */
const stillUp = (s, now) => senateUp(s.senate, now).filter((id) => !s.official[id + "|Senate"]);

/* A bill the President has been handed and has not yet signed or vetoed, as far as the record shows */
const onDesk = (bill) => !!bill.presented && !bill.vetoed && bill.stage !== "law";

/* Whether the bill's history on the page already shows this vote or the President's action, or that none can change anything */
function covered(bill, chamber) {
  if (chamber === "President") return !onDesk(bill);
  const station = chamber.toLowerCase() === bill.origin ? "first" : "second";
  return !!bill.rejected || STAGES.indexOf(bill.stage) >= STAGES.indexOf(station);
}

/* input: any of {house (parseHouse), senate ({next, notes, results}), news ([{feed, title, url, published}])} */
export function update(prev, input, bills, now) {
  const s = structuredClone(prev);
  if (input.house) s.house = input.house;
  if (input.senate) s.senate = input.senate;
  const byId = new Map(bills.map((b) => [b.id, b]));

  /* A window is the time during which a news story can start a report about that bill in that chamber */
  const open = (bill, chamber, since) => {
    const key = bill + "|" + chamber;
    s.windows[key] = { since: Math.min(since, s.windows[key]?.since ?? since), seen: now };
  };
  for (const v of s.house?.votes || []) open(v.bill, "House", v.since);
  for (const id of stillUp(s, now)) open(id, "Senate", Date.parse(s.senate.next));

  for (const source of [s.house, s.senate]) {
    for (const [bill, r] of Object.entries(source?.results || {})) {
      if (now - Date.parse(r.at) > KEEP_MS) continue;
      const key = bill + "|" + r.chamber;
      /* House only: the Senate's list gives a day and no time, so its results cannot be ordered against a window */
      if (source === s.house && s.windows[key]?.since > Date.parse(r.at)) { delete s.official[key]; continue; }  // voted on again since
      s.official[key] = { bill, ...r };
      delete s.reports[key];
      delete s.windows[key];
    }
  }

  const known = matcher(bills);
  const read = (input.news || []).map((item) => [item, claims(item, known)]);
  /* The Senate's feeds show no voice votes beforehand, so a headline naming one opens the window itself while the
     Senate sits. All are opened first, so another outlet's plain headline from the same read counts too. */
  if (senateSitting(s.senate, now)) {
    const convened = Date.parse(s.senate.next);
    for (const [item, found] of read) {
      for (const c of found) {
        if (c.chamber === "senate" && /^by /.test(c.how) && item.published > convened) open(c.bill, "Senate", convened);
      }
    }
  }
  for (const [item, found] of read) {
    for (const c of found) {
      const chamber = c.chamber[0].toUpperCase() + c.chamber.slice(1), key = c.bill + "|" + chamber;
      const window = s.windows[key], bill = byId.get(c.bill);
      let report = s.reports[key];
      /* A report already held can still be added to or corrected after its window has gone */
      const since = window ? window.since
        : report ? Date.parse(report.at)
        : chamber === "President" ? Date.parse(bill.updated + "T00:00:00-05:00")  // the day it was presented
        : undefined;
      if (since === undefined || item.published <= since || item.published > now + 5 * 60e3 || s.official[key] || covered(bill, chamber)) continue;
      if (report) report.latest ??= Date.parse(report.at);  // saved before reports kept it
      /* Start again for a later vote, or when a newer headline says the opposite */
      if (!report || report.latest <= window?.since || (report.outcome !== c.outcome && item.published > report.latest)) {
        report = s.reports[key] = { bill: c.bill, chamber, outcome: c.outcome, outlets: [], at: iso(item.published), latest: item.published, seen: now };
      }
      if (report.outcome !== c.outcome) continue;
      report.latest = Math.max(report.latest, item.published);
      const name = outlet(item.feed);
      if (!report.outlets.includes(name)) report.outlets.push(name);
      if (c.how && !report.hows?.includes(c.how)) (report.hows ??= []).push(c.how);
    }
  }

  /* Otherwise a report stays: it goes once the bill's history has that vote, or with its Congress */
  for (const [key, r] of Object.entries(s.reports)) {
    const bill = byId.get(r.bill);
    if ((bill && covered(bill, r.chamber)) || congressOn(Date.parse(r.at)) !== congressOn(now)) delete s.reports[key];
  }
  for (const [key, w] of Object.entries(s.windows)) if (now - w.seen > SESSION_MS) delete s.windows[key];
  for (const [key, r] of Object.entries(s.official)) if (now - Date.parse(r.at) > KEEP_MS) delete s.official[key];
  return s;
}

/* Seconds: house (0 = do not read), tick (until the next check), news and wires (at most this often; 0 = not at all) */
export function pace(s, now, bills = []) {
  const h = s.house, inHouse = houseSitting(h, now), inSenate = senateSitting(s.senate, now);
  const up = stillUp(s, now);
  const due = inHouse && h.series && now >= h.dueAt - 45e3;
  const house = !inHouse ? 0 : due ? 25 : h.series ? 60 : h.pending ? 120 : 300;
  const votes = inHouse ? h.votes : [];
  let news = 0;
  if (votes.length) news = due ? 45 : h.series || votes.some((v) => v.state === "underway") ? 120 : 300;
  if (up.length) news = Math.min(news || 90, 90);
  const wires = news ? Math.max(news, 60) : inSenate ? 300 : 3600;
  if (inSenate) news = news || 300;  // a voice vote is only heard of in the news
  /* A signing can come on any day, in session or not: the feeds are then read every 15 minutes (the GitHub job no faster) */
  const desk = bills.some(onDesk);
  if (desk) news = news || 900;
  let tick = Math.min(house || Infinity, up.length ? 60 : Infinity, inSenate ? 300 : Infinity);
  if (tick === Infinity) {
    const starts = [h?.next, s.senate?.next].map((t) => (Date.parse(t) - now) / 1000 - 120).filter((secs) => secs > 0);
    tick = Math.max(60, Math.min(3600, ...starts));
  }
  return { house, tick: Math.round(desk ? Math.min(tick, 900) : tick), news, wires };
}

/* The file the page and app read. Returns `previous` itself when nothing changed, so it is only published on change. */
export function liveFile(s, bills, now, previous = null) {
  const byId = new Map(bills.map((b) => [b.id, b]));
  const notes = {};
  const cutoff = new Date(now - KEEP_MS - 5 * HOUR).toISOString().slice(0, 16);
  for (const source of [s.house, s.senate]) {
    for (const [id, n] of Object.entries(source?.notes || {})) {
      if (n.at >= cutoff && (!notes[id] || n.at > notes[id].at)) notes[id] = n;
    }
  }
  const votes = (houseSitting(s.house, now) ? s.house.votes : []).map(({ bill, chamber, state }) => ({ bill, chamber, state }))
    .concat(stillUp(s, now).map((bill) => ({ bill, chamber: "Senate", state: "underway" })));
  const results = Object.values(s.official).filter((r) => byId.has(r.bill) && !covered(byId.get(r.bill), r.chamber));
  const held = Object.values(s.reports);
  /* how the vote went is said only while every headline that says it agrees */
  const reports = held.map(({ seen, latest, hows, ...r }) => (hows?.length === 1 ? { ...r, how: hows[0] } : r));
  const fresh = held.some((r) => now - r.seen < FRESH_MS);
  const content = {
    bills: Object.fromEntries(Object.entries(notes).sort()),
    houseNext: s.house?.next || "", senateNext: s.senate?.next || "",
    voteOn: votes.length > 0 || fresh,
    votes, results, reports,
  };
  if (previous) {
    const { checkedAt, ...old } = previous;
    if (JSON.stringify(old) === JSON.stringify(content)) return previous;
  }
  const after = previous ? Date.parse(previous.checkedAt) + 1000 : 0;
  return { ...content, checkedAt: iso(Math.max(now, after)) };
}

/* The iPhone app's copy of the live file, with nothing from the news: no reports, and `voteOn` rests on votes alone.
   Its time moves only when the rest does, so a report arriving changes nothing. Returns `previous` itself then. */
export function liveAppFile(live, previous = null) {
  const app = { ...live, reports: [], voteOn: live.votes.length > 0 };
  if (previous && JSON.stringify({ ...previous, checkedAt: app.checkedAt }) === JSON.stringify(app)) return previous;
  return app;
}
