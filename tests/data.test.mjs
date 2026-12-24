// Checks that the page draws at once, then takes whichever copy of the data is newer: GitHub's or Cloudflare's.
//   node tests/data.test.mjs
// Serves the site from the iPhone app's saved fixtures to made-up addresses, so it needs no network.
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { dirname, join, extname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const FIX = join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures");
const PREFIX = { bills: "window.TRACKER = ", live: "window.LIVE = ", buzz: "window.BUZZ = " };
const read = (name) => JSON.parse(readFileSync(join(FIX, name + ".json"), "utf8"));
/* One headline for every bill, so media buzz, which the page opens on, lists them all */
const data = (name) => name === "buzz" ? { ...read(name), counts: Object.fromEntries(read("bills").bills.map((b) => [b.id, 1])) } : read(name);
const TYPES = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html" };
const FIRST = data("bills").bills[0].id;

/* The fixture bills, stamped at this time, with the first bill renamed so it shows which copy was used */
const bills = (at, title) => { const d = data("bills"); d.generatedAt = "2026-12-20T" + at + "Z"; d.bills[0].title = title; return d; };
const LIST = { congress: 119, fields: ["type", "number", "title", "actionDate", "action", "stage"], bills: [["hr", 9999, "Zebra crossing act", "2026-12-01", "Referred.", "committee"]] };

const browser = await chromium.launch();
let failed = 0;
const contexts = [];

/* The dates of what Cloudflare has, as scripts/publish_data.py lists them */
const stamps = (cloud) => Object.fromEntries(["bills", "live", "buzz"].filter((n) => cloud[n + ".json"])
  .map((n) => [n, cloud[n + ".json"].generatedAt || cloud[n + ".json"].checkedAt]));

/* cloud: what Cloudflare has, by file name; a name it lacks does not answer. hold: Cloudflare answers only once this resolves */
async function open(cloud, asked = [], { hold, settle = true, path = "" } = {}) {
  const context = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  contexts.push(context);
  const page = await context.newPage();
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url()), headers = { "Access-Control-Allow-Origin": "*" };
    if (url.host === "data.test" || url.host === "raw.githubusercontent.com") {
      const name = url.pathname.split("/").pop();
      const up = Object.keys(cloud).length > 0;  // nothing there: Cloudflare does not answer at all
      const from = url.host === "data.test" ? (up ? { "stamps.json": stamps(cloud), ...cloud } : {}) : { "index.json": LIST };
      if (url.host === "data.test") await hold;
      asked.push(url.host + " " + name);
      return from[name] ? route.fulfill({ json: from[name], headers }) : route.abort();
    }
    if (url.host !== "site.test") return route.abort();
    const path = url.pathname === "/" ? "/index.html" : url.pathname;
    const name = path.match(/^\/data\/(\w+)\.js$/);
    const body = name ? PREFIX[name[1]] + JSON.stringify(name[1] === "bills" ? bills("12:00:00", "GitHub copy") : data(name[1])) + ";\n" : readFileSync(join(ROOT, path));
    return route.fulfill({ body, contentType: TYPES[extname(path)] });
  });
  await page.addInitScript(() => { window.DATA_URL = "http://data.test/data/"; window.LIVE_URL = ""; });
  await page.goto("http://site.test/" + path);
  await page.waitForSelector("#list li.card");
  if (settle) await page.evaluate(() => window.DATA_NEWER);
  return page;
}
const title = (page) => page.textContent(`#${FIRST}`);
async function test(name, fn) {
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await Promise.all(contexts.splice(0).map((c) => c.close())); }
}

await test("a newer copy on Cloudflare is used", async () => {
  const page = await open({ "bills.json": bills("13:00:00", "Cloudflare copy") });
  assert.match(await title(page), /Cloudflare copy/);
});

await test("the page is drawn before Cloudflare answers, then takes its newer copy", async () => {
  let release;
  const hold = new Promise((r) => { release = r; });
  const newer = bills("13:00:00", "Cloudflare copy");
  newer.bills.pop();
  const page = await open({ "bills.json": newer }, [], { hold, settle: false });
  assert.match(await title(page), /GitHub copy/);
  assert.ok(await page.isVisible("#checking"), "a spinner shows while waiting");
  const before = await page.textContent("#tally .total b");
  await page.click(`#${FIRST} .histtoggle`);
  release();
  await page.evaluate(() => window.DATA_NEWER);
  assert.match(await title(page), /Cloudflare copy/);
  assert.ok(await page.isHidden("#checking"), "and goes once the answer is in");
  assert.equal(Number(await page.textContent("#tally .total b")), Number(before) - 1);
  assert.equal(await page.getAttribute(`#${FIRST} .histtoggle`, "aria-expanded"), "true", "what was opened stays open");
});

await test("a newer copy does not replace a search typed while a link's bill was missing", async () => {
  let release;
  const newer = bills("13:00:00", "Cloudflare copy");
  newer.bills.push({ ...newer.bills[0], id: "hr8888", number: "H.R. 8888", twin: undefined });
  const page = await open({ "bills.json": newer }, [], { hold: new Promise((r) => { release = r; }), settle: false, path: "#hr8888" });
  await page.fill("#q", "2347");
  release();
  await page.evaluate(() => window.DATA_NEWER);
  assert.equal(await page.inputValue("#q"), "2347");
});

await test("only files Cloudflare has newer are downloaded", async () => {
  const asked = [];
  await open({ "bills.json": bills("12:00:00", "Cloudflare copy"), "live.json": data("live"), "buzz.json": data("buzz") }, asked);
  assert.deepEqual(asked.filter((a) => a.startsWith("data.test") && !a.endsWith("index.json")), ["data.test stamps.json"]);
});

await test("a search already on screen is redrawn from the newer copy", async () => {
  let release;
  const hold = new Promise((r) => { release = r; });
  const page = await open({ "bills.json": bills("13:00:00", "Zebra Cloudflare copy") }, [], { hold, settle: false, path: "?q=2347" });
  release();
  await page.evaluate(() => window.DATA_NEWER);
  assert.match(await title(page), /Zebra Cloudflare copy/);
});

await test("an older copy on Cloudflare is ignored", async () => {
  const page = await open({ "bills.json": bills("11:00:00", "Cloudflare copy") });
  assert.match(await title(page), /GitHub copy/);
});

await test("with Cloudflare unreachable the page shows the GitHub copy", async () => {
  const page = await open({});
  assert.match(await title(page), /GitHub copy/);
  assert.ok(await page.isHidden("#checking"));
  assert.equal((await page.textContent("#unreached")).trim(), "New data can\u2019t be reached.");
});

await test("a newer file that does not arrive says so too", async () => {
  const page = await open({ "stamps.json": { bills: "2026-12-20T13:00:00Z" } });
  assert.match(await title(page), /GitHub copy/);
  assert.match(await page.textContent("#unreached"), /reached/);
});

await test("with Cloudflare answering, nothing is said", async () => {
  const page = await open({ "bills.json": bills("11:00:00", "Cloudflare copy") });
  assert.equal(await page.textContent("#unreached"), "");
});

await test("an empty list from Cloudflare is never used", async () => {
  const page = await open({ "bills.json": { generatedAt: "2026-12-20T13:00:00Z", bills: [] } });
  assert.match(await title(page), /GitHub copy/);
});

await test("the list of every bill comes from Cloudflare, or from GitHub when it cannot", async () => {
  const asked = [];
  let page = await open({ "bills.json": bills("12:00:00", "Cloudflare copy"), "index.json": LIST }, asked);
  await page.fill("#q", "zebra");
  await page.waitForSelector("#hr9999");
  assert.ok(!asked.includes("raw.githubusercontent.com index.json"));
  page = await open({}, asked);
  await page.fill("#q", "zebra");
  await page.waitForSelector("#hr9999");
  assert.ok(asked.includes("raw.githubusercontent.com index.json"));
});

await test("when Cloudflare has fallen behind, the list of every bill comes from GitHub", async () => {
  const asked = [];
  const page = await open({ "bills.json": bills("11:00:00", "Cloudflare copy"), "index.json": LIST }, asked, { path: "?q=zebra" });
  await page.waitForSelector("#hr9999");
  assert.ok(asked.includes("raw.githubusercontent.com index.json"));
  assert.ok(!asked.includes("data.test index.json"));
});

await browser.close();
console.log(failed ? failed + " failed" : "all passed");
process.exit(failed ? 1 : 0);
