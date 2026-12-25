// Checks how an open page takes in the vote watcher's live file.
//   node tests/live.test.mjs
// Serves the site from the iPhone app's saved fixtures to a made-up address, so it needs no network.
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { dirname, join, extname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const FIX = join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures");
const NOW = new Date("2026-12-20T20:00:00Z");
const PREFIX = { bills: "window.TRACKER = ", live: "window.LIVE = ", buzz: "window.BUZZ = " };
const read = (name) => JSON.parse(readFileSync(join(FIX, name + ".json"), "utf8"));
/* One headline for every bill, so media buzz, which the page opens on, lists them all */
const data = (name) => name === "buzz" ? { ...read(name), counts: Object.fromEntries(read("bills").bills.map((b) => [b.id, 1])) } : read(name);
const TYPES = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/json" };

/* A House bill that is still waiting on its first vote */
const BILL = data("bills").bills.find((b) => b.origin === "house" && b.stage === "committee").id;
const copy = (at, over = {}) => ({ bills: {}, houseNext: "", senateNext: "", voteOn: true, votes: [], results: [], reports: [], checkedAt: "2026-12-20T" + at + "Z", ...over });
const report = (over) => ({ bill: BILL, chamber: "House", outcome: "passed", outlets: ["AP"], at: "2026-12-20T19:59:00Z", ...over });
const result = (over) => ({ bill: BILL, chamber: "House", passed: true, final: true, at: "2026-12-20T15:00:00-05:00", note: "House passed 300-100, Dec 20", ...over });

const browser = await chromium.launch();
let failed = 0;
const contexts = [];

/* world.live is what the watcher answers next; null means it is unreachable */
async function open(world) {
  const context = await browser.newContext({ timezoneId: "America/New_York", locale: "en-US", viewport: { width: 1000, height: 900 } });
  contexts.push(context);
  const page = await context.newPage();
  world.asked = 0;
  const bills = data("bills");
  if (world.stalled) bills.bills.find((b) => b.id === BILL).stalled = world.stalled;
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.host === "watch.test") {
      world.asked++;
      return world.live ? route.fulfill({ json: world.live, headers: { "Access-Control-Allow-Origin": "*" } }) : route.abort();
    }
    if (url.host !== "site.test") return route.abort();
    const path = url.pathname === "/" ? "/index.html" : url.pathname;
    const name = path.match(/^\/data\/(\w+)\.(js|json)$/);
    let body;
    if (name && name[1] === "live" && name[2] === "json") body = JSON.stringify(world.github || data("live"));
    else if (name) body = PREFIX[name[1]] + JSON.stringify(name[1] === "bills" ? bills : data(name[1])) + ";\n";
    else body = readFileSync(join(ROOT, path));
    return route.fulfill({ body, contentType: TYPES[extname(path)] });
  });
  await page.addInitScript((url) => { window.LIVE_URL = url; }, "http://watch.test/live.json");
  await page.clock.install({ time: NOW });
  await page.goto("http://site.test/");
  await page.waitForSelector("#list li.card");
  return page;
}
const later = async (page, seconds) => { await page.clock.runFor(seconds * 1000); await page.waitForTimeout(100); };
const unofficial = (page) => page.$$eval(`#${BILL} .hist li.unofficial`, (li) => li.map((x) => x.lastChild.textContent));
const done = (page) => page.$$eval(`#${BILL} .main > .meter .track > .node.done`, (n) => n.length);
async function test(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await Promise.all(contexts.splice(0).map((c) => c.close())); }
}

await test("a news report is written in orange in the history, and the line does not move", async () => {
  const page = await open({ live: copy("20:00:00", { reports: [report()] }) });
  await later(page, 1);
  assert.deepEqual(await unofficial(page), ["AP reports the House passed this bill. Not yet official."]);
  const [color, session] = await page.evaluate((id) => [getComputedStyle(document.querySelector(`#${id} li.unofficial`)).color, "rgb(255, 154, 46)"], BILL);
  assert.equal(color, session);
  assert.equal(await done(page), 2);
});

await test("two outlets are named together", async () => {
  const page = await open({ live: copy("20:00:00", { reports: [report({ outlets: ["AP", "Reuters"], outcome: "rejected" })] }) });
  await later(page, 1);
  assert.deepEqual(await unofficial(page), ["AP and Reuters report the House rejected this bill. Not yet official."]);
});

await test("more than two outlets: two are named, then \"and more\"", async () => {
  const page = await open({ live: copy("20:00:00", { reports: [report({ outlets: ["AP", "The Hill", "Roll Call"] })] }) });
  await later(page, 1);
  assert.deepEqual(await unofficial(page), ["AP, The Hill and more report the House passed this bill. Not yet official."]);
});

await test("a report says the count or how the vote was taken, when the file has it", async () => {
  const page = await open({ live: copy("20:00:00", { reports: [report({ how: "218-210" })] }) });
  await later(page, 1);
  assert.deepEqual(await unofficial(page), ["AP reports the House passed this bill 218-210. Not yet official."]);
});

/* A bill on the President's desk */
const DESK = data("bills").bills.find((b) => b.presented && b.stage !== "law" && !b.vetoed).id;
const meterOf = (page) => page.$eval(`#${DESK} .main > .meter`, (m) => { const copy = m.cloneNode(true); copy.querySelector(".pop")?.remove(); return copy.outerHTML; });

await test("a reported signing shows in History and the popup, and the progress line does not move", async () => {
  const world = { live: copy("20:00:00") };
  const page = await open(world);
  await later(page, 1);
  const before = await meterOf(page);
  world.live = copy("20:01:00", { reports: [report({ bill: DESK, chamber: "President", outcome: "signed", outlets: ["AP", "UPI"] })] });
  await later(page, 11);
  assert.deepEqual(await page.$$eval(`#${DESK} .hist li.unofficial`, (li) => li.map((x) => x.lastChild.textContent)),
    ["AP and UPI report the President signed this bill. Not yet official."]);
  assert.equal(await meterOf(page), before);
  assert.match(await page.$eval(`#${DESK} .main .pop`, (pop) => pop.textContent), /\nSigned, not yet official$/);
});

await test("a reported veto is not shown for a bill that is not on the President's desk", async () => {
  const page = await open({ live: copy("20:00:00", { reports: [report({ chamber: "President", outcome: "vetoed" })] }) });
  await later(page, 1);
  assert.deepEqual(await unofficial(page), []);
});

await test("an open page picks up the official result, keeping what was opened", async () => {
  const world = { live: copy("20:00:00", { reports: [report()] }) };
  const page = await open(world);
  await later(page, 1);
  await page.click(`#${BILL} .histtoggle`);
  world.live = copy("20:01:00", { voteOn: false, results: [result()] });
  await later(page, 11);
  assert.deepEqual(await unofficial(page), []);
  assert.equal(await done(page), 3);
  assert.equal(await page.getAttribute(`#${BILL} .histtoggle`, "aria-expanded"), "true");
});

await test("a vote that fell short moves nothing", async () => {
  const page = await open({ live: copy("20:00:00", { results: [result({ passed: false })] }) });
  await later(page, 1);
  assert.equal(await done(page), 2);
});

await test("a copy older than the one the page has is ignored", async () => {
  const world = { live: copy("20:05:00", { reports: [report()] }) };
  const page = await open(world);
  await later(page, 1);
  world.live = copy("20:00:00");
  await later(page, 25);
  assert.equal((await unofficial(page)).length, 1);
});

await test("it asks every 10 seconds while a vote is on, otherwise once a minute", async () => {
  const world = { live: copy("20:00:00") };
  const page = await open(world);
  for (let i = 0; i < 6; i++) await later(page, 10);
  assert.ok(world.asked >= 6, "asked " + world.asked);
  world.live = copy("20:01:00", { voteOn: false });
  await later(page, 11);
  const before = world.asked;
  for (let i = 0; i < 5; i++) await later(page, 10);
  assert.ok(world.asked - before <= 1, "asked " + (world.asked - before) + " times in 50 seconds");
});

await test("with the watcher unreachable the page reads the GitHub copy", async () => {
  const world = { live: null, github: { bills: { [BILL]: { chamber: "House", note: "House began debate, Dec 20", at: "2026-12-20T15:00" } }, checkedAt: "2026-12-20T19:59:00Z" } };
  const page = await open(world);
  await later(page, 2);
  assert.equal((await page.textContent(`#${BILL} .main > .meter .pop`)).replace(/\u00a0/g, " "), "House began debate, Dec 20");
});

await test("an official passage vote lifts the stalled mark at once", async () => {
  const world = { live: copy("20:00:00"), stalled: "Failed in House, 205-216 (needed two-thirds)" };
  const page = await open(world);
  await later(page, 1);
  assert.ok(await page.$(`#${BILL} .node.wait.stalled`), "marked while the failed vote is the latest");
  world.live = copy("20:01:00", { voteOn: false, results: [result()] });
  await later(page, 11);
  assert.equal(await done(page), 3, "the line moved");
  assert.ok(!(await page.$(`#${BILL} .node.stalled`)), "the next station is not marked");
});

await browser.close();
console.log(failed ? failed + " failed" : "all passed");
process.exit(failed ? 1 : 0);
