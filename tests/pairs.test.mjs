// Checks how the page draws a bill and its partner when one of them has become law.
//   node tests/pairs.test.mjs
// Renders the site from the iPhone app's saved fixtures with the clock fixed, so it needs no network.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const FIX = join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures");
const NOW = "2026-12-20T20:00:00Z";
const PREFIX = { bills: "window.TRACKER = ", live: "window.LIVE = ", buzz: "window.BUZZ = " };

const browser = await chromium.launch();
let failed = 0;
const contexts = [];  // every page a test opens is closed when the test ends, so memory does not pile up

/* Render the page with the fixture data, after `edit` has changed the bills (parsed JSON) */
async function open(edit = () => {}, options = {}) {
  const site = mkdtempSync(join(tmpdir(), "pairs-"));
  for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
  mkdirSync(join(site, "data"));
  for (const [name, prefix] of Object.entries(PREFIX)) {
    const data = JSON.parse(readFileSync(join(FIX, name + ".json"), "utf8"));
    if (name === "bills") edit(data);
    /* one headline for every bill, so media buzz, which the page opens on, lists them all */
    if (name === "buzz") data.counts = Object.fromEntries(JSON.parse(readFileSync(join(FIX, "bills.json"), "utf8")).bills.map((b) => [b.id, 1]));
    writeFileSync(join(site, "data", name + ".js"), prefix + JSON.stringify(data) + ";\n");
  }
  const context = await browser.newContext({ timezoneId: "America/New_York", locale: "en-US", viewport: { width: 1000, height: 900 }, ...options });
  contexts.push(context);
  const page = await context.newPage();
  await page.clock.setFixedTime(new Date(NOW));
  await page.addInitScript(() => { window.LIVE_URL = ""; });
  await page.goto("file://" + join(site, "index.html"));
  await page.waitForSelector("#list li.card");
  return page;
}
async function openTwin(page, id) {
  await page.click(`#${id} .twintoggle`);
  await page.waitForSelector(`#tw-${id} .meter`);
  return `#tw-${id}`;
}
/* Hover and read in one step: a late scroll event (from the click before) hides the popup in between */
async function tipOver(page, selector, i) {
  return page.$eval(`${selector} .hit:nth-child(${i + 1})`, (hit) => {
    hit.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    const t = document.getElementById("tip");
    return t.hidden ? null : t.innerText.replace(/\u00a0/g, " ");
  });
}
async function test(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;  // ONLY="text" runs just the tests whose name contains it
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await Promise.all(contexts.splice(0).map((c) => c.close())); }
}

await test("a twin whose partner became law stops at a dashed stop, grey, with nothing after it", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");  // S. 4487 never left Introduced; H.R. 8552 is law
  const meter = `${twin} .meter`;
  assert.ok(await page.$(`${meter}.gone`), "the twin's line is marked gone");
  assert.equal((await page.$$(`${meter} .track > .node`)).length, 2, "only the reached station and the dashed stop are drawn");
  assert.ok(await page.$(`${meter} .track > .node.done`), "the reached station is filled");
  assert.ok(await page.$(`${meter} .track > .node.gone-stop`), "the first station it never reached is dashed");
  assert.deepEqual(await page.$$eval(`${meter} .scale span`, (s) => s.map((x) => x.textContent)), ["Introduced", "Committee"]);
  assert.ok(!(await page.$(`${twin} .merge path`)), "no line rises to the other bill's President station");
  assert.ok(!(await page.$(`${meter} .pop`)), "a superseded line has no next-session popup");
});

await test("tapping the dashed stop says the other bill became law", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");
  assert.equal(await tipOver(page, `${twin} .meter`, 1), "Superseded\nH.R. 8552 became law, Nov 23");
});

await test("a bill whose partner is on the President's desk is superseded too", async () => {
  const page = await open();
  assert.ok(!(await page.$("#s4631 .meter.gone")), "S. 4631 itself is the one on the desk");
  assert.equal((await page.$$("#s4631 .meter .track > .node")).length, 5);
  const twin = await openTwin(page, "s4631");  // H.R. 5578 passed the House; S. 4631 was presented Dec 18
  assert.ok(await page.$(`${twin} .meter.gone`), "H.R. 5578 is grey");
  assert.equal((await page.$$(`${twin} .meter .track > .node`)).length, 4, "the dashed stop is the Senate");
  assert.ok(!(await page.$(`${twin} .merge path`)), "no joining line into a President station it never reached");
  assert.equal(await tipOver(page, `${twin} .meter`, 3), "Superseded\nS. 4631 was presented to the President, Dec 18");
});

await test("a bill that is itself presented is never grey, even if its partner is too", async () => {
  const page = await open((data) => {
    data.bills.find((x) => x.id === "s4631").twin.presented = true;  // pretend H.R. 5578 was also presented
  });
  assert.ok(!(await page.$("#s4631 .meter.gone")));
  const twin = await openTwin(page, "s4631");
  assert.ok(!(await page.$(`${twin} .meter.gone`)));
});

await test("a partner that is neither presented nor law leaves the bill alone", async () => {
  const page = await open((data) => {
    const b = data.bills.find((x) => x.id === "s4631");
    delete b.presented; delete b.cleared;  // pretend S. 4631 has not reached the President
  });
  const twin = await openTwin(page, "s4631");
  assert.ok(!(await page.$(`${twin} .meter.gone`)));
});

await test("a partner line that is not grey shows the next-session popup on its waiting station", async () => {
  const page = await open((data) => {
    const b = data.bills.find((x) => x.id === "s4631");
    delete b.presented; delete b.cleared;  // S. 4631 is not on the President's desk, so H.R. 5578 is still live
  });
  const twin = await openTwin(page, "s4631");  // H.R. 5578 passed the House; the Senate is next
  const pop = (await page.textContent(`${twin} .meter .pop`)).replace(/\u00a0/g, " ");
  assert.match(pop, /^Next session Dec 21, 10 AM ET$/);
  assert.notEqual(await page.$eval(`${twin} .meter .pop`, (el) => el.style.width), "", "the popup is fitted to its text when the companion opens");
});

await test("a superseded line says so to a screen reader", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");
  assert.match(await page.getAttribute(`${twin} .track`, "aria-valuetext"), /superseded/i);
});

await test("a tracked bill whose partner is on the President's desk draws its own line grey too", async () => {
  const page = await open();  // H.R. 3857 passed the House; its twin S. 2437 was presented Dec 18
  assert.ok(await page.$("#hr3857 > .main > .meter.gone"), "H.R. 3857's own line is grey");
  assert.equal((await page.$$("#hr3857 > .main > .meter .track > .node")).length, 4, "the dashed stop is the Senate");
  assert.ok(!(await page.$("#s2437 > .main > .meter.gone")), "S. 2437 itself is the one on the desk");
  const twin = await openTwin(page, "hr3857");
  assert.ok(!(await page.$(`${twin} .merge path`)), "no purple line into H.R. 3857's unlit President circle");
});

await test("a tracked bill whose partner became law draws its own line grey too", async () => {
  const page = await open((data) => {
    const b = data.bills.find((x) => x.id === "hr3857");
    b.twin.stage = "law"; delete b.twin.presented;  // pretend S. 2437 was signed
  });
  assert.ok(await page.$("#hr3857 > .main > .meter.gone"));
  assert.equal(await tipOver(page, "#hr3857 > .main > .meter", 3), "Superseded\nS. 2437 became law, Dec 18");
});

await test("a partner line with no joining line shows its own President station", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr3857");  // H.R. 3857 is grey, so S. 2437's line does not join it
  assert.equal(await page.$eval(`${twin} .meter .track > .node:last-of-type`, (el) => getComputedStyle(el).display), "block");
  assert.equal(await page.$eval(`${twin} .meter .scale span:last-child`, (el) => getComputedStyle(el).visibility), "visible");
  const pop = (await page.textContent(`${twin} .meter .pop`)).replace(/\u00a0/g, " ");
  assert.equal(pop, "Presented to the President, Dec 18");
});

await test("a partner line that joins its bill hides its own President station", async () => {
  const page = await open();
  const twin = await openTwin(page, "s4103");  // neither S. 4103 nor H.R. 2709 is presented or law
  assert.equal(await page.$eval(`${twin} .meter .track > .node:last-of-type`, (el) => getComputedStyle(el).display), "none");
  assert.ok(await page.$(`${twin} .merge path`), "the joining line is drawn");
});

await test("the lines join only while both bills are active: a voted-down or vetoed bill breaks the join", async () => {
  for (const [name, mark] of [["voted down", { rejected: true }], ["vetoed", { vetoed: true }]]) {
    const page = await open((data) => { Object.assign(data.bills.find((x) => x.id === "s4103").twin, mark); });
    const twin = await openTwin(page, "s4103");  // H.R. 2709's line, marked dead
    assert.ok(!(await page.$(`${twin} .merge path`)), name + ": no joining line to or from a dead bill");
    assert.equal(await page.$eval(`${twin} .meter .track > .node:last-of-type`, (el) => getComputedStyle(el).display), "block", name + ": it keeps its own President station");
  }
  const page = await open((data) => { Object.assign(data.bills.find((x) => x.id === "s4103"), { rejected: true }); });
  const twin = await openTwin(page, "s4103");  // the bill itself is dead, its partner is not
  assert.ok(!(await page.$(`${twin} .merge path`)), "a dead bill's partner does not join it either");
});

/* Colors at rest: reduced motion draws every line finished, so there is no purple-to-outcome fade to wait for */
const REST = { reducedMotion: "reduce" };
const ORANGE = "rgb(255, 154, 46)", RED = "rgb(255, 42, 74)", PURPLE_RGB = "rgb(149, 117, 220)";
const segColor = (page, sel) => page.$eval(`${sel} .fill .seg`, (el) => getComputedStyle(el).backgroundColor);
const nodeColor = (page, sel, n) => page.$$eval(`${sel} .track > .node`, (nodes, i) => getComputedStyle(nodes[i - 1]).borderTopColor, n);

await test("an unresolved veto draws the whole line orange, not just the ring", async () => {
  const page = await open((data) => { data.bills.find((x) => x.id === "s4631").vetoed = true; }, REST);
  assert.ok(await page.$("#s4631 > .main > .meter.veto"), "the line is marked as an unresolved veto");
  assert.equal(await segColor(page, "#s4631 > .main > .meter"), ORANGE, "the line itself is orange");
  assert.equal(await nodeColor(page, "#s4631 > .main > .meter", 1), ORANGE, "the stations along it are orange");
  assert.equal(await nodeColor(page, "#s4631 > .main > .meter", 5), ORANGE, "and so is the ring at the President station");
});

await test("a veto that stands is red, and a normal bill is still purple", async () => {
  const page = await open((data) => { Object.assign(data.bills.find((x) => x.id === "s4631"), { vetoed: true, vetoFinal: true }); }, REST);
  assert.equal(await segColor(page, "#s4631 > .main > .meter"), RED);
  assert.ok(!(await page.$("#s4631 > .main > .meter.veto")), "a final veto is not an unresolved one");
  const plain = await open(() => {}, REST);
  assert.equal(await segColor(plain, "#s2754 > .main > .meter"), PURPLE_RGB);
});

const LOST = "Blocked in Senate, 49-50 (needed 60)";
const stall = (id, label = LOST, more = {}) => (data) => Object.assign(data.bills.find((x) => x.id === id), { stalled: label }, more);
const popOf = async (page, id) => (await page.$eval(`#${id} .main > .meter .pop`, (p) => p.textContent)).replace(/\u00a0/g, " ").replace("\n", " ");

await test("a stalled bill turns its line orange and says which vote it lost", async () => {
  const page = await open(stall("hr9640"), REST);  // passed the House, waiting on the Senate
  assert.ok(await page.$("#hr9640 .node.wait.stalled"), "the waiting station is marked stalled");
  assert.ok(await page.$("#hr9640 .main .meter.veto"), "the whole line is orange");
  assert.equal(await popOf(page, "hr9640"), LOST);
  assert.equal(await page.$eval("#hr9640 .pop", (p) => p.textContent), "Blocked in Senate, 49-50\n(needed 60)", "the tally stays whole");
  const [ring, orange] = await page.$eval("#hr9640 .node.stalled", (n) => [getComputedStyle(n).borderTopColor,
    getComputedStyle(document.documentElement).getPropertyValue("--session").trim()]);
  assert.equal(ring, "rgb(255, 154, 46)");
  assert.equal(orange, "#ff9a2e");
  assert.match(await page.$eval("#hr9640 .main > .meter .track", (t) => t.getAttribute("aria-valuetext")), /Blocked in Senate, 49-50/);
});

await test("a bill voted down for good, or expired with its Congress, has no stalled mark", async () => {
  for (const [id, more] of [["sjres49", {}], ["hr9640", { congress: 118 }]]) {
    const page = await open(stall(id, LOST, more));
    assert.ok(!(await page.$(`#${id} .node.stalled`)), id);
    assert.ok(!(await page.$eval("#" + id, (c) => c.innerText.includes("49-50"))), id);
  }
});

await browser.close();
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
