import test from "node:test";
import assert from "node:assert/strict";
import { empty, update, pace, liveFile, liveAppFile } from "../src/state.js";
import { at } from "./util.js";

const BILLS = [
  { id: "hr11270", number: "H.R. 11270", origin: "house", stage: "committee", title: "Farm Act of 2026" },
  { id: "s4103", number: "S. 4103", origin: "senate", stage: "committee", title: "Save Our Sequoias Act" },
];
const house = (over = {}) => ({ votes: [], pending: 0, series: false, dueAt: 0, results: {}, notes: {}, last: at("14:00:00"), finished: false, next: "", ...over });
const ordered = (over) => house({ votes: [{ bill: "hr11270", chamber: "House", state: "ordered", since: at("14:00:00") }], pending: 1, ...over });
const item = (title, published = at("14:10:00"), feed = "Associated Press") => ({ feed, title, url: "https://x.test/a", published });
const result = (over) => ({ chamber: "House", passed: true, final: true, at: "2026-12-16T18:00:00-05:00", note: "House passed 1-0, Dec 16", ...over });
const run = (steps) => steps.reduce((s, [now, input]) => update(s, input, BILLS, at(now)), empty());

test("a report during an expected vote is shown, naming each outlet once", () => {
  const s = run([["14:11:00", { house: ordered(), news: [item("House passes Farm Act")] }],
    ["14:12:00", { news: [item("House passes Farm Act"), item("House approves Farm Act", at("14:11:00"), "Reuters")] }]]);
  const live = liveFile(s, BILLS, at("14:12:00"));
  assert.deepEqual(live.reports, [{ bill: "hr11270", chamber: "House", outcome: "passed", outlets: ["AP", "Reuters"], at: "2026-12-16T19:10:00Z" }]);
  assert.equal(live.voteOn, true);
});

test("a story from before the vote, or with no vote expected, does not count", () => {
  assert.deepEqual(liveFile(run([["14:11:00", { house: ordered(), news: [item("House passes Farm Act", at("13:00:00"))] }]]), BILLS, at("14:11:00")).reports, []);
  assert.deepEqual(liveFile(run([["14:11:00", { house: house(), news: [item("House passes Farm Act")] }]]), BILLS, at("14:11:00")).reports, []);
});

test("the official result replaces the report, and it does not come back", () => {
  const s = run([["14:11:00", { house: ordered(), news: [item("House passes Farm Act")] }],
    ["18:01:00", { house: house({ results: { hr11270: result() } }), news: [item("House passes Farm Act")] }]]);
  const live = liveFile(s, BILLS, at("18:01:00"));
  assert.deepEqual(live.reports, []);
  assert.deepEqual(live.results, [{ bill: "hr11270", ...result() }]);
});

const reported = () => run([["14:11:00", { house: ordered(), news: [item("House passes Farm Act")] }]]);
const after = (hours) => at("14:11:00") + hours * 3600e3;

test("a newer headline saying the opposite replaces the report, and the older one cannot take it back", () => {
  const passed = item("House passes Farm Act"), rejected = item("House rejects Farm Act", at("14:20:00"), "Reuters");
  const s = run([["14:11:00", { house: ordered(), news: [passed] }],
    ["14:21:00", { news: [rejected, passed] }],
    ["14:22:00", { news: [passed, rejected] }]]);
  assert.deepEqual(liveFile(s, BILLS, at("14:22:00")).reports,
    [{ bill: "hr11270", chamber: "House", outcome: "rejected", outlets: ["Reuters"], at: "2026-12-16T19:20:00Z" }]);
});

test("an opposite headline older than the latest agreeing one does not replace the report", () => {
  const first = item("House passes Farm Act"), later = item("House approves Farm Act", at("14:30:00"), "Reuters");
  const s = run([["14:31:00", { house: ordered(), news: [first, later, item("House rejects Farm Act", at("14:20:00"), "UPI")] }]]);
  assert.deepEqual(liveFile(s, BILLS, at("14:31:00")).reports.map((r) => [r.outcome, r.outlets]), [["passed", ["AP", "Reuters"]]]);
});

/* 13 hours on, the time in which news could open a report has run out */
const nextDay = () => update(reported(), { house: house() }, BILLS, after(13));
const reportsAt = (s, hours) => liveFile(s, BILLS, after(hours)).reports.map((r) => [r.outcome, r.outlets, r.at]);

test("an opposite headline still replaces the report after the vote is over", () => {
  const s = update(nextDay(), { news: [item("House rejects Farm Act", after(14), "Reuters")] }, BILLS, after(14));
  assert.deepEqual(reportsAt(s, 14), [["rejected", ["Reuters"], "2026-12-17T09:11:00Z"]]);
});

test("a later vote on the same bill starts a new report instead of adding to the old one", () => {
  const votes = [{ bill: "hr11270", chamber: "House", state: "ordered", since: after(48) }];
  const s = update(nextDay(), { house: house({ votes }), news: [item("House passes Farm Act", after(49), "Reuters")] }, BILLS, after(49));
  assert.deepEqual(reportsAt(s, 49), [["passed", ["Reuters"], "2026-12-18T20:11:00Z"]]);
});

test("a report goes once the bill history has the bill voted down for good", () => {
  const failed = BILLS.map((b) => ({ ...b, rejected: true }));
  const s = update(reported(), {}, failed, after(20));
  assert.deepEqual(liveFile(s, failed, after(20)).reports, []);
});

test("a report stays until something official replaces it", () => {
  const s = update(reported(), { house: house() }, BILLS, after(48));
  assert.equal(liveFile(s, BILLS, after(48)).reports.length, 1);
});

test("a report saved by the version before this one can still be replaced", () => {
  const saved = reported();
  delete saved.reports["hr11270|House"].latest;
  const s = update(saved, { news: [item("House rejects Farm Act", at("14:20:00"))] }, BILLS, at("14:21:00"));
  assert.equal(liveFile(s, BILLS, at("14:21:00")).reports[0].outcome, "rejected");
});

test("only a report under 3 hours old keeps pages checking fast", () => {
  const s = update(reported(), { house: house() }, BILLS, after(2));
  assert.equal(liveFile(s, BILLS, after(2)).voteOn, true);
  assert.equal(liveFile(s, BILLS, after(4)).voteOn, false);
});

test("a report goes once the bill history has that vote", () => {
  const caught = BILLS.map((b) => ({ ...b, stage: "first" }));
  const s = update(reported(), {}, caught, after(20));
  assert.deepEqual(liveFile(s, caught, after(20)).reports, []);
});

test("a report does not carry into the next Congress, where bill numbers start over", () => {
  const january = Date.parse("2027-01-04T15:00:00Z");
  assert.deepEqual(liveFile(update(reported(), {}, BILLS, january), BILLS, january).reports, []);
});

test("a result the bill history already has is dropped", () => {
  const s = run([["18:01:00", { house: house({ results: { hr11270: result() } }) }]]);
  const caught = BILLS.map((b) => ({ ...b, stage: "first" }));
  assert.deepEqual(liveFile(s, caught, at("18:05:00")).results, []);
});

test("Senate reports need the Senate sitting with the bill up", () => {
  const senate = { next: "2026-12-16T10:00:00-05:00", notes: { s4103: { chamber: "Senate", note: "Senate cloture agreed 90-1, Dec 16", at: "2026-12-16T00:00" } }, results: {} };
  const news = [item("Senate passes Save Our Sequoias Act")];
  assert.equal(liveFile(run([["14:11:00", { senate, news }]]), BILLS, at("14:11:00")).reports.length, 1);
  assert.equal(liveFile(run([["14:11:00", { senate: { ...senate, notes: {} }, news }]]), BILLS, at("14:11:00")).reports.length, 0);
});

test("the pace follows the design's table", () => {
  const p = (input, now = "14:05:00") => pace(update(empty(), input, BILLS, at(now)), at(now));
  assert.equal(p({ house: house({ finished: true, next: "2026-12-18T09:00:00-05:00" }) }).house, 0, "no chamber sitting");
  assert.equal(p({ house: house() }).tick, 300);
  assert.equal(p({ house: ordered() }).tick, 120);
  assert.equal(p({ house: ordered({ series: true, dueAt: at("14:20:00") }) }).tick, 60);
  assert.equal(p({ house: ordered({ series: true, dueAt: at("14:05:30") }) }).tick, 25);
});

test("news and the GitHub job run only as fast as the vote calls for", () => {
  const p = (input) => pace(update(empty(), input, BILLS, at("14:05:00")), at("14:05:00"));
  assert.equal(p({ house: house() }).news, 0);
  assert.equal(p({ house: house() }).wires, 3600, "only to learn the Senate's schedule");
  assert.equal(p({ house: ordered() }).news, 300);
  assert.equal(p({ house: ordered({ series: true, dueAt: at("14:20:00") }) }).news, 120);
  assert.equal(p({ house: ordered({ series: true, dueAt: at("14:05:00") }) }).news, 45);
  assert.equal(p({ senate: { next: "2026-12-16T10:00:00-05:00", notes: {}, results: {} } }).wires, 300);
});

test("asleep, it wakes just before the next meeting", () => {
  const s = update(empty(), { house: house({ finished: true, next: "2026-12-16T15:00:00-05:00" }) }, BILLS, at("14:30:00"));
  assert.equal(pace(s, at("14:30:00")).tick, 28 * 60);
});

test("the file's time moves only when its content does, and always forward", () => {
  const a = liveFile(update(empty(), { house: house() }, BILLS, at("14:00:00")), BILLS, at("14:00:00"));
  const same = liveFile(update(empty(), { house: house() }, BILLS, at("14:05:00")), BILLS, at("14:05:00"), a);
  assert.equal(same, a);
  const changed = liveFile(update(empty(), { house: ordered() }, BILLS, at("14:00:00")), BILLS, at("13:00:00"), a);
  assert.ok(changed.checkedAt > a.checkedAt);
});

test("a bill that fell short can be reported on again when it is voted on again", () => {
  const failed = { hr11270: result({ passed: false, final: false, at: "2026-12-16T13:00:00-05:00" }) };
  const s = run([["14:11:00", { house: ordered({ results: failed }), news: [item("House passes Farm Act")] }]]);
  assert.equal(liveFile(s, BILLS, at("14:11:00")).reports.length, 1);
});

test("a Senate result stays when the Senate convened after noon, and the next morning", () => {
  const notes = { s4103: { chamber: "Senate", note: "Senate passed 60-40, Dec 16", at: "2026-12-16T00:00" } };
  const results = { s4103: { chamber: "Senate", passed: true, final: true, at: "2026-12-16T12:00:00-05:00", note: "Senate passed 60-40, Dec 16" } };
  const monday = { next: "2026-12-16T15:00:00-05:00", notes, results };
  const first = run([["17:30:00", { senate: monday }]]);
  assert.equal(liveFile(first, BILLS, at("17:30:00")).results.length, 1);
  assert.equal(liveFile(first, BILLS, at("17:30:00")).votes.length, 0, "a passed bill is no longer up");
  const tomorrow = { ...monday, next: "2026-12-17T10:00:00-05:00" };
  const later = update(first, { senate: tomorrow }, BILLS, at("17:30:00") + 17 * 3600e3);
  assert.equal(liveFile(later, BILLS, at("17:30:00") + 17 * 3600e3).results.length, 1);
});

const desk = BILLS.map((b) => b.id === "hr11270" ? { ...b, stage: "second", presented: true, updated: "2026-12-15" } : b);
const signing = item("Trump signs Farm Act into law");
const heard = (bills, news = [signing], now = "14:11:00", prev = empty()) => update(prev, { news }, bills, at(now));

test("a signing or veto is reported for a bill on the President's desk", () => {
  const s = heard(desk, [signing, item("Trump signs Farm Act", at("14:12:00"), "UPI")], "14:13:00");
  assert.deepEqual(liveFile(s, desk, at("14:13:00")).reports,
    [{ bill: "hr11270", chamber: "President", outcome: "signed", outlets: ["AP", "UPI"], at: "2026-12-16T19:10:00Z" }]);
});

test("no signing is reported for a bill not yet presented, or from news before it was", () => {
  assert.deepEqual(liveFile(heard(BILLS), BILLS, at("14:11:00")).reports, []);
  const stale = item("Trump signs Farm Act into law", Date.parse("2026-12-14T12:00:00-05:00"));
  assert.deepEqual(liveFile(heard(desk, [stale]), desk, at("14:11:00")).reports, []);
});

test("a signing report is dropped once the bill is law or vetoed", () => {
  for (const over of [{ stage: "law" }, { vetoed: true }]) {
    const settled = desk.map((b) => ({ ...b, ...over }));
    const s = update(heard(desk), {}, settled, at("15:00:00"));
    assert.deepEqual(liveFile(s, settled, at("15:00:00")).reports, []);
    assert.deepEqual(liveFile(heard(settled), settled, at("14:11:00")).reports, []);
  }
});

test("while a bill is on the President's desk the news is read gently, out of session too", () => {
  const p = pace(empty(), at("14:05:00"), desk);
  assert.equal(p.news, 900);
  assert.ok(p.tick <= 900);
  assert.equal(p.wires, 3600, "the GitHub job is not run any faster");
  assert.equal(pace(empty(), at("14:05:00"), BILLS).news, 0);
});

const hows = (...titles) => liveFile(run([["14:11:00", { house: ordered(), news: titles.map((t, i) => item(t, at("14:10:00"), "Feed" + i)) }]]), BILLS, at("14:11:00")).reports[0].how;

test("a report carries the count only when the headlines that give one agree", () => {
  assert.equal(hows("House passes Farm Act", "House passes Farm Act 218-210"), "218-210");
  assert.equal(hows("House passes Farm Act 218-210", "House passes Farm Act 219-210"), undefined);
  assert.equal(hows("House passes Farm Act 219-210", "House passes Farm Act 218-210", "House passes Farm Act 219-210"), undefined);
});

const quiet = { next: "2026-12-16T10:00:00-05:00", notes: {}, results: {} };

test("a Senate voice vote counts while the Senate sits, though no roll call put the bill up", () => {
  const plain = item("Senate passes Save Our Sequoias Act", at("14:09:00"), "UPI");
  const voice = item("Senate passes Save Our Sequoias Act by voice vote");
  const s = run([["14:11:00", { senate: quiet, news: [plain, voice] }]]);
  assert.deepEqual(liveFile(s, BILLS, at("14:11:00")).reports.map((r) => [r.how, r.outlets]), [["by voice vote", ["UPI", "AP"]]]);
});

test("a voice vote headline from before the Senate met, or while it is out, does not count", () => {
  const count = (senate, published) => liveFile(run([["14:11:00", { senate, news: [item("Senate passes Save Our Sequoias Act by unanimous consent", published)] }]]), BILLS, at("14:11:00")).reports.length;
  assert.equal(count(quiet, at("09:00:00")), 0);
  assert.equal(count({ ...quiet, next: "2026-12-17T10:00:00-05:00" }, at("14:10:00")), 0);
});

test("while the Senate sits the news is read, to catch a voice vote", () => {
  assert.equal(pace(update(empty(), { senate: quiet }, BILLS, at("14:05:00")), at("14:05:00")).news, 300);
});

/* live-app.json is what the iPhone app reads: nothing in it may come from the news */
const live = (steps, now, previous) => liveFile(run(steps), BILLS, at(now), previous);

test("live-app has no reports", () => {
  const website = live([["14:11:00", { house: ordered(), news: [item("House passes Farm Act")] }]], "14:11:00");
  const app = liveAppFile(website);
  assert.deepEqual(app.reports, []);
  assert.deepEqual(app, { ...website, reports: [] });
});

test("live-app voteOn is false when only a report is fresh", () => {
  const website = liveFile(update(reported(), { house: house() }, BILLS, after(1)), BILLS, after(1));
  assert.equal(website.voteOn, true);
  assert.equal(liveAppFile(website).voteOn, false);
});

test("live.json is unchanged by making the app's file", () => {
  const website = live([["14:11:00", { house: ordered(), news: [item("House passes Farm Act")] }]], "14:11:00");
  const before = structuredClone(website);
  liveAppFile(website);
  assert.deepEqual(website, before);
  assert.equal(website.reports.length, 1);
});

test("a news report does not change the app's file, its time included", () => {
  const quietly = live([["14:05:00", { house: ordered() }]], "14:05:00");
  const app = liveAppFile(quietly);
  const heard = live([["14:05:00", { house: ordered() }], ["14:11:00", { news: [item("House passes Farm Act")] }]], "14:11:00", quietly);
  assert.ok(heard.checkedAt > quietly.checkedAt);
  assert.equal(liveAppFile(heard, app), app);
  const voted = live([["18:01:00", { house: house({ results: { hr11270: result() } }) }]], "18:01:00", heard);
  assert.equal(liveAppFile(voted, app).checkedAt, voted.checkedAt);
  assert.equal(liveAppFile(voted, app).results.length, 1);
});
