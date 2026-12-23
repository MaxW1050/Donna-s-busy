// Checks that the page takes whichever copy of the data is newer: GitHub's or Cloudflare's.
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
const data = (name) => JSON.parse(readFileSync(join(FIX, name + ".json"), "utf8"));
const TYPES = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html" };
const FIRST = data("bills").bills[0].id;

/* The fixture bills, stamped at this time, with the first bill renamed so it shows which copy was used */
const bills = (at, title) => { const d = data("bills"); d.generatedAt = "2026-12-20T" + at + "Z"; d.bills[0].title = title; return d; };
const LIST = { congress: 119, fields: ["type", "number", "title", "actionDate", "action", "stage"], bills: [["hr", 9999, "Zebra crossing act", "2026-12-01", "Referred.", "committee"]] };

const browser = await chromium.launch();
let failed = 0;
const contexts = [];

/* cloud: what Cloudflare has, by file name; a name it lacks does not answer */
async function open(cloud, asked = []) {
  const context = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  contexts.push(context);
  const page = await context.newPage();
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url()), headers = { "Access-Control-Allow-Origin": "*" };
    if (url.host === "data.test" || url.host === "raw.githubusercontent.com") {
      const name = url.pathname.split("/").pop();
      const from = url.host === "data.test" ? cloud : { "index.json": LIST };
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
  await page.goto("http://site.test/");
  await page.waitForSelector("#list li.card");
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

await test("an older copy on Cloudflare is ignored", async () => {
  const page = await open({ "bills.json": bills("11:00:00", "Cloudflare copy") });
  assert.match(await title(page), /GitHub copy/);
});

await test("with Cloudflare unreachable the page shows the GitHub copy", async () => {
  const page = await open({});
  assert.match(await title(page), /GitHub copy/);
});

await test("an empty list from Cloudflare is never used", async () => {
  const page = await open({ "bills.json": { generatedAt: "2026-12-20T13:00:00Z", bills: [] } });
  assert.match(await title(page), /GitHub copy/);
});

await test("the list of every bill comes from Cloudflare, or from GitHub when it cannot", async () => {
  const asked = [];
  let page = await open({ "index.json": LIST }, asked);
  await page.fill("#q", "zebra");
  await page.waitForSelector("#hr9999");
  assert.ok(!asked.includes("raw.githubusercontent.com index.json"));
  page = await open({}, asked);
  await page.fill("#q", "zebra");
  await page.waitForSelector("#hr9999");
  assert.ok(asked.includes("raw.githubusercontent.com index.json"));
});

await browser.close();
console.log(failed ? failed + " failed" : "all passed");
process.exit(failed ? 1 : 0);
