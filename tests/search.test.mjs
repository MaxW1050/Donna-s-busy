// Checks the order of the page and searching every bill.
//   node tests/search.test.mjs
// Renders the site from the iPhone app's saved bills; the list of every bill is served by the test, so it needs no network.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const BILLS = JSON.parse(readFileSync(join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures", "bills.json"), "utf8"));
const many = Array.from({ length: 60 }, (_, i) => ["s", 7000 + i, `Widget Act ${i}`, "2026-01-01", "Referred.", "introduced"]);
const INDEX = {
  congress: 119, generatedAt: "2026-12-20T12:00:00Z", fields: ["type", "number", "title", "actionDate", "action", "stage"],
  bills: [["hr", 9999, "Lighthouse <b>Repair</b> Act", "2026-03-02", "Referred to the Committee on Rules.", "introduced"],
          ["sres", 9998, "A lighthouse resolution", "2026-12-01", "Agreed to in Senate.", "first"], ...many,
          ["hr", 9997, "Criminal Justice Act", "2026-02-01", "Referred.", "introduced"]],
};

const browser = await chromium.launch();
let failed = 0;
const contexts = [];
/* A full card, as scripts/update_cards.py publishes it, for the resolution in the list */
const CARD = {
  id: "sres9998", congress: 119, number: "S.Res. 9998", origin: "senate", title: "A lighthouse resolution",
  summary: "This resolution thanks keepers. Sponsored by Sen. Ann Lee (D-ME).", stage: "first", updated: "2026-12-01",
  status: "Senate passed the bill by voice vote.", next: "", tips: {}, congressUrl: "https://www.congress.gov/x",
  events: [{ date: "2026-11-01", text: "Introduced in the Senate." }, { date: "2026-12-01", text: "Senate passed the bill by voice vote." }],
  listed: [{}, ["2026-12-01", "Agreed to in Senate."], null],
  twin: { id: "hr9996", number: "H.R. 9996", origin: "house", title: "Twin", stage: "committee", updated: "2026-11-02", tips: {}, congressUrl: "https://www.congress.gov/y", how: "text" },
};
const CARDS = { congress: 119, bills: [CARD] };
/* One headline for every bill, so media buzz, which the page opens on, lists them all. `buzz: null` for none. */
const all = (bills) => ({ counts: Object.fromEntries(bills.bills.map((b) => [b.id, 1])) });
async function open({ index = INDEX, url = "", bills = BILLS, buzz = all(bills), cards = null, older = null, olderCards = null, live = null, asked = [], hold = null, now = null, names = null, common = null } = {}) {
  const site = mkdtempSync(join(tmpdir(), "search-"));
  for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
  mkdirSync(join(site, "data"));
  writeFileSync(join(site, "data", "bills.js"), "window.TRACKER = " + JSON.stringify(bills) + ";\n");
  if (live) writeFileSync(join(site, "data", "live.js"), "window.LIVE = " + JSON.stringify(live) + ";\n");
  if (buzz) writeFileSync(join(site, "data", "buzz.js"), "window.BUZZ = " + JSON.stringify(buzz) + ";\n");
  const context = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  contexts.push(context);
  await context.route(/^https:/, async (route) => {
    const url = route.request().url(), headers = { "access-control-allow-origin": "*" };
    if (url.endsWith("/data/names.json")) return names ? route.fulfill({ json: names, headers }) : route.abort();
    if (url.endsWith("/data/common_names.json")) return common ? route.fulfill({ json: common, headers }) : route.abort();
    const data = url.includes("bill-index-119") ? older : url.includes("bill-cards-119") ? olderCards
      : url.includes("bill-index") ? index : url.includes("bill-cards") ? cards : undefined;
    if (data === undefined) return route.abort();
    asked.push(url.includes("bill-cards") ? "cards" : "index");
    if (url.includes("bill-cards")) await hold;
    return data ? route.fulfill({ json: data, headers }) : route.fulfill({ status: 404, headers });
  });
  const page = await context.newPage();
  if (now) await page.clock.setFixedTime(new Date(now));
  await page.goto("file://" + join(site, "index.html") + url);
  await page.waitForSelector("#tally .total");  // drawn; a search link may match no bill of the page's own
  return page;
}
async function test(name, fn) {
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await Promise.all(contexts.splice(0).map((c) => c.close())); }
}
const cardTexts = (page) => page.$$eval("#list li.card", (cards) => cards.map((c) => c.innerText.replace(/\s+/g, " ")));
/* Search, and wait for the list of every bill to arrive: its matches are the best ones in these searches */
const search = async (page, q) => {
  await page.fill("#q", q);
  await page.waitForFunction(() => /lighthouse|widget/i.test(document.querySelector("#list li.card h2")?.textContent || ""));
};

const UPDATED = Object.fromEntries(BILLS.bills.map((b) => [b.id, b.updated]));
const drawnIds = (page) => page.$$eval("#list li.card", (c) => c.map((x) => x.id));
/* Headlines for some of the saved bills, fewest first in page order so that a right answer is not an accident */
const BUZZ = { counts: Object.fromEntries(BILLS.bills.slice(-5).map((b, i) => [b.id, i + 1])) };
const newestMovedFirst = (ids) => assert.deepEqual(ids.map((i) => UPDATED[i]), ids.map((i) => UPDATED[i]).sort().reverse());

await test("the page opens on media buzz, from most headlines to fewest", async () => {
  const page = await open({ buzz: BUZZ });
  const options = await page.$$eval("#sort option", (o) => o.map((x) => x.textContent));
  assert.deepEqual(options.slice(0, 2), ["Media buzz", "Recently moved"]);
  assert.equal(await page.inputValue("#sort"), "buzz");
  const counts = (await drawnIds(page)).map((id) => BUZZ.counts[id] || 0);
  assert.deepEqual(counts, counts.slice().sort((a, b) => b - a));
  assert.equal(counts[0], 5);
});

await test("media buzz lists only the bills with headlines, and says search finds the rest", async () => {
  const page = await open({ buzz: BUZZ });
  assert.deepEqual((await drawnIds(page)).sort(), Object.keys(BUZZ.counts).sort());
  assert.match(await page.innerText("#list"), /search to find any other bill/i);
});

await test("with no headlines at all, media buzz says so and points to Recently moved", async () => {
  const page = await open({ buzz: null });
  assert.equal((await drawnIds(page)).length, 0);
  assert.match(await page.innerText("#list"), /no bills in the news.*Recently moved/is);
});

await test("the sort menu is outlined in purple while it is ordering the list", async () => {
  const page = await open();
  const outlined = () => page.$eval("#sort", (s) => {
    const probe = document.body.appendChild(document.createElement("i"));
    probe.style.color = "var(--law)";
    const purple = getComputedStyle(probe).color;
    probe.remove();
    return getComputedStyle(s).borderTopColor === purple;
  });
  assert.equal(await outlined(), true, "Media buzz at startup");
  await page.click('#tally [data-show="law"]');
  assert.equal(await outlined(), false, "a count is showing its own bills");
  await page.click('#tally [data-show="law"]');
  assert.equal(await outlined(), true, "back to the whole page");
  await search(page, "lighthouse");
  assert.equal(await outlined(), false, "a search is ordered by best match");
});

await test("the sort menu offers media buzz and recently moved only", async () => {
  const page = await open();
  assert.deepEqual(await page.$$eval("#sort option", (o) => o.map((x) => x.value)), ["buzz", "updated"]);
});

/* A page with many more bills than any view draws: 40 laws and 3 still in committee, newest first by number */
const made = (id, stage, updated) => ({ id, number: "H.R. " + id.slice(2), origin: "house", title: "Act " + id, summary: "", stage, updated, status: "Moved.", tips: {}, events: [], congressUrl: "https://www.congress.gov/x" });
const LOTS = { counts: [{ congress: 119, law: 60, desk: 0, vetoed: 0, second: 0, first: 0, committee: 3, introduced: 18000, rejected: 0 }],
  bills: [...Array.from({ length: 25 }, (_, i) => made("hr" + (100 + i), "law", `2026-11-${String(25 - i).padStart(2, "0")}`)),
          ...[1, 2, 3].map((n) => made("hr" + n, "committee", `2026-12-0${4 - n}`))] };
const LOTS_INDEX = { ...INDEX, bills: Array.from({ length: 60 }, (_, i) =>
  ["hr", 100 + i, "Act hr" + (100 + i), i < 25 ? LOTS.bills[i].updated : `2026-01-${String(60 - i).padStart(2, "0")}`, "Became Public Law.", "law"]) };
const lawIds = (n) => Array.from({ length: n }, (_, i) => "hr" + (100 + i));

await test("a link to a bill the view leaves out searches for it", async () => {
  const page = await open({ buzz: null, url: "#" + BILLS.bills[3].id });
  await page.waitForSelector(`#list li.card[id="${BILLS.bills[3].id}"]`);
  assert.equal(await page.inputValue("#q"), BILLS.bills[3].number);
});

await test("a companion's number leads to its card even when the view leaves it out", async () => {
  const own = BILLS.bills.find((b) => b.twin);
  const bills = structuredClone(BILLS);
  bills.bills = bills.bills.filter((b) => b.id !== own.twin.id);
  bills.bills.push({ ...structuredClone(own), ...own.twin, twin: undefined });
  const page = await open({ bills, buzz: { counts: { [own.id]: 1 } } });
  await page.click(`[id="${own.id}"] .twintoggle`);
  await page.click(`[id="${own.id}"] a.twinlink`);
  await page.waitForSelector(`#list li.card[id="${own.twin.id}"]`);
});

await test("recently moved draws the 25 newest", async () => {
  const page = await open({ bills: LOTS, url: "?sort=updated" });
  const ids = await drawnIds(page);
  assert.equal(ids.length, 25);
  assert.deepEqual(ids.slice(0, 4), ["hr1", "hr2", "hr3", "hr100"]);
});

await test("the counts cover the whole Congress, not just the bills on the page", async () => {
  const page = await open({ bills: LOTS });
  assert.equal(await page.textContent('#tally [data-show="law"] b'), "60");
  assert.equal(await page.textContent("#tally .total"), "18,063 bills introduced. Search to find any of them.");
});

await test("a count lists 25 with nothing downloaded, and Show more brings in the rest", async () => {
  const asked = [];
  const page = await open({ bills: LOTS, index: LOTS_INDEX, asked });
  await page.click('#tally [data-show="law"]');
  assert.deepEqual(await drawnIds(page), lawIds(25));
  assert.deepEqual(asked, []);
  await page.click("#list button.more");
  await page.waitForFunction(() => document.querySelectorAll("#list li.card").length === 50);
  assert.deepEqual(await drawnIds(page), lawIds(50));
  await page.click("#list button.more");
  assert.deepEqual(await drawnIds(page), lawIds(60));
  assert.equal(await page.$("#list button.more"), null);
  await page.click('#tally [data-show="first"]');
  await page.click('#tally [data-show="law"]');
  assert.equal((await drawnIds(page)).length, 25);  // starts over
});

await test("each count includes every bill that got at least that far", async () => {
  const counts = [{ congress: 119, law: 60, desk: 7, vetoed: 1, second: 2, first: 10, agreed: 4, committee: 3, introduced: 100, rejected: 5, rejectedAfterPassing: 2, overridden: 1, concurrent: 4 }];
  const page = await open({ bills: { ...LOTS, counts } });
  assert.deepEqual(await page.$$eval("#tally .parts button", (b) => b.map((x) => x.textContent.trim())), [
    "82 passed at least one chamber", "70 passed both chambers", "64 sent or cleared to the President",
    "60 became law", "2 vetoed by the President", "5 voted down"]);
  assert.equal(await page.textContent("#tally .total b"), "188");
  const color = (key) => page.$eval(`#tally [data-show="${key}"] b`, (b) => getComputedStyle(b).color);
  assert.equal(await color("vetoed"), await color("rejected"));  // both red
});

await test("an overridden veto is among the vetoed, and a concurrent resolution never reaches the President", async () => {
  const over = { ...made("hr100", "law", "2026-11-25"), overridden: true };
  const conres = { ...made("hr1", "second", "2026-12-03"), number: "H.Con.Res. 1", cleared: true };
  const page = await open({ bills: { bills: [over, conres] } });
  await page.click('#tally [data-show="vetoed"]');
  assert.deepEqual(await drawnIds(page), ["hr100"]);
  await page.click('#tally [data-show="cleared"]');
  assert.deepEqual(await drawnIds(page), ["hr100"]);
  await page.click('#tally [data-show="second"]');
  assert.deepEqual(await drawnIds(page), ["hr1", "hr100"]);
});

await test("a concurrent resolution both chambers passed is finished, not headed to the President", async () => {
  const conres = { ...made("hr1", "second", "2026-12-03"), number: "H.Con.Res. 1", cleared: true };
  const page = await open({ bills: { bills: [conres] }, url: "?sort=updated" });
  assert.equal(await page.getAttribute("#hr1 .main .track", "aria-valuetext"), "Passed the Senate");
  assert.equal(await page.$("#hr1 .main .pop"), null);
  assert.equal(await page.$("#hr1 .main .node.wait"), null);
});

await test("once the Congress has ended, desk bills and agreed resolutions are not counted as expired", async () => {
  const counts = [{ congress: 119, law: 60, desk: 7, vetoed: 0, second: 2, first: 10, agreed: 4, committee: 3, introduced: 100, rejected: 0 }];
  const page = await open({ bills: { ...LOTS, counts }, now: "2027-02-10T20:00:00Z" });
  const count = (key) => page.textContent(`#tally [data-show="${key}"] b`);
  assert.equal(await count("cleared"), "67");
  assert.equal(await count("first"), "79");  // what expired had still passed
  assert.equal(await count("expired"), "111");  // 2 + 6 + 3 + 100
});

await test("Show more leaves the page where it was", async () => {
  const long = { ...LOTS_INDEX, bills: [...LOTS_INDEX.bills, ...Array.from({ length: 30 }, (_, i) => ["hr", 200 + i, "Old act", "2025-06-01", "Became Public Law.", "law"])] };
  const page = await open({ bills: LOTS, index: long, url: "?show=law" });
  await page.click("#list button.more");
  await page.waitForFunction(() => document.querySelectorAll("#list li.card").length === 50);
  const [before, after] = await page.evaluate(() => {
    const button = document.querySelector("#list button.more");
    button.scrollIntoView({ block: "center", behavior: "instant" });
    button.focus({ preventScroll: true });
    const y = scrollY;
    button.click();
    return new Promise((done) => setTimeout(() => done([y, scrollY]), 500));
  });
  assert.equal(after, before);
});

await test("Show more says when the rest cannot be loaded", async () => {
  const page = await open({ bills: LOTS, index: null, url: "?show=law" });
  await page.click("#list button.more");
  await page.waitForFunction(() => /could not load/i.test(document.getElementById("list").innerText));
  assert.equal((await drawnIds(page)).length, 25);
});

await test("recently moved is kept in the address and survives a reload; media buzz leaves none", async () => {
  const page = await open({ buzz: BUZZ });
  await page.selectOption("#sort", "updated");
  assert.match(page.url(), /\?sort=updated$/);
  await page.reload();
  await page.waitForSelector("#list li.card");
  assert.equal(await page.inputValue("#sort"), "updated");
  newestMovedFirst(await drawnIds(page));
  await page.selectOption("#sort", "buzz");
  assert.doesNotMatch(page.url(), /sort=/);
});

await test("a bill that is not on the page is found by number, dots and spaces ignored", async () => {
  const page = await open();
  for (const q of ["hr 9999", "H.R.9999", "9999"]) {
    await search(page, q);
    const rows = await cardTexts(page);
    assert.equal(rows.length, 1, q);
    assert.match(rows[0], /H\.R\. 9999.*Lighthouse <b>Repair<\/b> Act/);  // shown as text, never as markup
  }
  assert.equal(await page.getAttribute("#list li.card a.origin", "href"), "https://www.congress.gov/bill/119th-congress/house-bill/9999");
  assert.equal(await page.$$eval("#list > li", (l) => l.length), 1);  // nothing else listed, no "no match"
  assert.ok(await page.$("#list li.card .meter .node"), "drawn like any bill, with its progress line");
  assert.equal(await page.$("#list .histtoggle"), null);
});

await test("a title search puts the closer match first, and follows the chamber filter", async () => {
  const page = await open();
  await search(page, "lighthouse");
  assert.deepEqual((await cardTexts(page)).map((r) => r.match(/(H\.R\.|S\.Res\.) \d+/)[0]), ["H.R. 9999", "S.Res. 9998"]);  // title starts with it, then title holds it
  await page.selectOption("#chamber", "house");
  assert.equal((await cardTexts(page)).length, 1);
});

await test("a search is one list, best match first, whether or not the bill was on the page", async () => {
  const bills = structuredClone(BILLS);
  bills.bills[0].summary = "Also pays for a lighthouse.";  // on the page, but only its summary matches
  const page = await open({ bills });
  await search(page, "lighthouse");
  const order = await page.$$eval("#list > li", (l) => l.map((x) => x.id));
  assert.deepEqual(order, ["hr9999", "sres9998", bills.bills[0].id]);
  await page.fill("#q", "");
  await page.waitForFunction((n) => document.querySelectorAll("#list li.card").length === n, bills.bills.length);
});

await test("only 20 results are drawn, and the page says so", async () => {
  const page = await open();
  await search(page, "widget");
  await page.waitForFunction(() => document.querySelectorAll("#list li.card").length === 20);
  assert.match(await page.innerText("#list"), /20 of 60/);
});

await test("while searching, the sort menu is off and the number of matches is announced", async () => {
  const page = await open();
  await search(page, "lighthouse");
  assert.equal(await page.isDisabled("#sort"), true);
  assert.equal(await page.textContent("#found[role=status]"), "2 bills found");
  await page.fill("#q", "");
  await page.waitForFunction(() => !document.getElementById("sort").disabled);
  assert.equal(await page.textContent("#found"), "");
});

await test("words are searched from the third letter, bill numbers at once", async () => {
  const page = await open();
  await search(page, "lighthouse");
  await page.fill("#q", "li");
  await page.waitForFunction((n) => document.querySelectorAll("#list li.card").length === n, BILLS.bills.length);
  assert.equal(await page.isDisabled("#sort"), false);  // still the page as it was
  await page.evaluate(() => { document.querySelector("#list li.card").dataset.kept = "1"; });
  await page.fill("#q", "lh");
  await page.waitForTimeout(400);
  assert.equal(await page.getAttribute("#list li.card", "data-kept"), "1");  // nothing changed, so nothing redrawn
  await page.fill("#q", "s 7000");
  await page.waitForSelector("#s7000");
  await page.fill("#q", "99");
  await page.waitForFunction(() => document.getElementById("sort").disabled);
});

await test("a phrase is not matched with its spaces taken out", async () => {
  const page = await open();
  await search(page, "lighthouse");
  await page.fill("#q", "in a");  // "criminal" holds "ina"
  await page.waitForFunction(() => !/lighthouse/i.test(document.querySelector("#list").innerText));
  assert.doesNotMatch(await page.innerText("#list"), /Criminal Justice Act/);
});

await test("a search result gets its full card, fetched only once someone searches", async () => {
  const asked = [];
  const page = await open({ cards: CARDS, asked });
  await page.waitForTimeout(300);
  assert.ok(!asked.includes("cards"));
  await page.fill("#q", "lighthouse");
  await page.waitForSelector("#sres9998 .sum");
  assert.match(await page.innerText("#sres9998"), /thanks keepers.*View companion.*History/is);
  assert.equal(await page.textContent("#sres9998 .sum .who.p-d"), "Ann Lee");  // a name only the card mentions
  await page.click("#sres9998 .twintoggle");
  await page.waitForSelector("#sres9998 .twin .meter");
  assert.equal(await page.$("#hr9999 .sum"), null);  // no card for this one: it stays short
});

await test("the companion's steps on a full card have their tooltips", async () => {
  const twin = { ...CARD.twin, tips: { introduced: "Introduced in the House, Nov 2, 2026." } };
  const page = await open({
    cards: { congress: 119, bills: [{ ...CARD, twin }] },
    index: { ...INDEX, bills: [...INDEX.bills, ["hr", 9996, "Twin", "2026-11-02", "Referred.", "committee"]] },  // also in the list
  });
  await page.fill("#q", "lighthouse");
  await page.click("#sres9998 .twintoggle");
  await page.hover('#sres9998 .twin .hit[data-i="0"]');
  assert.match(await page.innerText("body"), /Introduced in the House, Nov 2/);
});

await test("cards arriving do not close what was opened", async () => {
  const bills = structuredClone(BILLS);
  const own = bills.bills.find((b) => b.events.length > 1);
  own.summary = "Also pays for a lighthouse.";
  let release;
  const page = await open({ cards: CARDS, bills, hold: new Promise((r) => { release = r; }) });
  await page.fill("#q", "lighthouse");
  await page.waitForSelector("#sres9998");  // the search is drawn
  await page.click(`[id="${own.id}"] .histtoggle`);
  release();
  await page.waitForSelector("#sres9998 .sum");
  assert.equal(await page.getAttribute(`[id="${own.id}"] .histtoggle`, "aria-expanded"), "true");
});

await test("a card older than the bill's latest action is not used", async () => {
  const stale = { congress: 119, bills: [{ ...CARD, listed: [{}, ["2026-10-01", "Referred."], null] }] };
  const page = await open({ cards: stale });
  await page.fill("#q", "lighthouse");
  await page.waitForSelector("#sres9998");
  await page.waitForTimeout(400);
  assert.equal(await page.$("#sres9998 .sum"), null);
});

await test("a short card shows a spinner only while additional information is downloading", async () => {
  for (const cards of [CARDS, null]) {  // arriving, or failing
    let release;
    const page = await open({ cards, hold: new Promise((r) => { release = r; }) });
    await search(page, "lighthouse");
    assert.ok(await page.isVisible("#sres9998 .spinner"));
    assert.match(await page.innerText("#sres9998"), /Loading additional information/);
    assert.equal(await page.$("#hr9999 .spinner"), null);  // only introduced, so it never gets a full card
    assert.equal(await page.$(`#list li.card[id="${BILLS.bills[0].id}"] .spinner`), null);
    release();
    await page.waitForFunction(() => !document.querySelector("#list .spinner"));
  }
});

await test("a long title stops at three lines, and is there in full on hover", async () => {
  const title = "Providing for consideration of the bill to amend the lighthouse act. ".repeat(12).trim();
  const page = await open({ index: { ...INDEX, bills: [["hres", 1189, title, "2026-04-22", "Referred.", "committee"]] } });
  await page.setViewportSize({ width: 375, height: 760 });
  await search(page, "lighthouse");
  const lines = await page.$eval("#hres1189 h2", (h) => Math.round(h.clientHeight / parseFloat(getComputedStyle(h).lineHeight)));
  assert.equal(lines, 3);
  assert.equal(await page.getAttribute("#hres1189 h2", "title"), title);
});

await test("on a phone the two menus share a row", async () => {
  const page = await open();
  await page.setViewportSize({ width: 375, height: 760 });
  const [a, b] = await page.$$eval("#chamber, #sort", (els) => els.map((e) => e.getBoundingClientRect().top));
  assert.equal(a, b);
});

await test("a shared search link works once the list arrives", async () => {
  const page = await open({ url: "?q=lighthouse" });
  await page.waitForSelector("#hr9999");
});

await test("with no list, the page still searches its own bills and says what is missing", async () => {
  const page = await open({ index: null });
  await page.fill("#q", "zzzz");
  await page.waitForFunction(() => /could not load/i.test(document.getElementById("list").innerText));
  await page.fill("#q", "");
  await page.waitForSelector("#list li.card");
  assert.doesNotMatch(await page.innerText("#list"), /could not load/i);
});

/* The counts a bill is in: every point it got to, and how it ended */
const countsOf = (b) => {
  const reach = b.stage === "law" || b.cleared || b.vetoed ? 3 : b.stage === "second" ? 2 : b.stage === "first" ? 1 : 0;
  return [...["first", "second", "cleared"].slice(0, reach), ...(b.stage === "law" ? ["law"] : b.vetoed ? ["vetoed"] : b.rejected ? ["rejected"] : [])];
};
const shownIds = (page) => page.$$eval("#list li.card", (c) => c.map((x) => x.id).sort());
const idsWith = (status) => BILLS.bills.filter((b) => countsOf(b).includes(status)).map((b) => b.id).sort();
const pressed = (page) => page.$$eval('#tally [aria-pressed="true"]', (b) => b.map((x) => x.dataset.show));

await test("tapping a count shows only those bills, and tapping it again shows them all", async () => {
  const page = await open();
  const statuses = await page.$$eval("#tally .parts button", (b) => b.map((x) => x.dataset.show));
  assert.ok(statuses.length > 1);
  for (const status of statuses) {
    await page.click(`#tally [data-show="${status}"] b`);  // the number itself
    assert.deepEqual(await shownIds(page), idsWith(status), status);
    assert.deepEqual(await pressed(page), [status]);
    assert.equal(Number(await page.textContent(`#tally [data-show="${status}"] b`)), idsWith(status).length);
  }
  await page.click(`#tally [data-show="${statuses.at(-1)}"]`);
  assert.equal((await shownIds(page)).length, BILLS.bills.length);
  assert.deepEqual(await pressed(page), []);
});

await test("a count clears a search and the chamber filter, so it shows as many bills as it says", async () => {
  const page = await open();
  await page.selectOption("#chamber", "senate");
  await search(page, "lighthouse");
  await page.click('#tally [data-show="law"]');
  assert.equal(await page.inputValue("#q"), "");
  assert.equal(await page.inputValue("#chamber"), "all");
  assert.deepEqual(await shownIds(page), idsWith("law"));
});

await test("starting a search drops the count filter", async () => {
  const page = await open();
  await page.click('#tally [data-show="law"]');
  await search(page, "lighthouse");
  assert.deepEqual(await pressed(page), []);
  await page.fill("#q", "");
  await page.waitForFunction((n) => document.querySelectorAll("#list li.card").length === n, BILLS.bills.length);
});

await test("the chosen count is kept in the address", async () => {
  const page = await open({ url: "?show=law" });
  assert.deepEqual(await shownIds(page), idsWith("law"));
  assert.deepEqual(await pressed(page), ["law"]);
  await page.click('#tally [data-show="law"]');
  assert.doesNotMatch(page.url(), /show=/);
  await page.click('#tally [data-show="cleared"]');
  assert.match(page.url(), /\?show=cleared/);
  const bad = await open({ url: "?show=nonsense" });
  assert.equal((await shownIds(bad)).length, BILLS.bills.length);
});

await test("a count works from the keyboard and keeps the focus", async () => {
  const page = await open();
  await page.focus('#tally [data-show="law"]');
  await page.keyboard.press("Enter");
  assert.deepEqual(await shownIds(page), idsWith("law"));
  assert.equal(await page.evaluate(() => document.activeElement.dataset.show), "law");
});

await test("a law is counted and labeled as having become law, signed or not", async () => {
  const page = await open();
  assert.match(await page.textContent('#tally [data-show="law"]'), /^\d+\s*became law$/);
  assert.equal(await page.getAttribute("#list li.card:has(> .main > .meter.ok) .main .track", "aria-valuetext"), "Became law");
  assert.match(await page.textContent("#key li:last-child"), /signs it, or it becomes law without a signature/);
});

await test("tapping the total of bills on the page brings the whole page back", async () => {
  const page = await open();
  await page.click('#tally [data-show="law"]');
  await page.selectOption("#chamber", "house");
  assert.equal(await page.$eval("#tally .total button", (b) => getComputedStyle(b).borderBottomWidth), "0px");  // no line under it
  await page.click("#tally .total b");  // the number itself
  assert.equal((await shownIds(page)).length, BILLS.bills.length);
  assert.deepEqual(await pressed(page), []);
  assert.equal(await page.inputValue("#chamber"), "all");
  assert.doesNotMatch(page.url(), /\?/);
  await search(page, "lighthouse");
  await page.click("#tally .total button");
  assert.equal(await page.inputValue("#q"), "");
  assert.equal((await shownIds(page)).length, BILLS.bills.length);
});

await test("a line starts drawing as soon as it shows at the bottom of the screen", async () => {
  const page = await open();
  await page.setViewportSize({ width: 375, height: 700 });
  const meter = page.locator("#list li.card .meter").nth(5);
  /* scroll so the top of the line itself sits `gap` pixels above the bottom edge (negative: still below it) */
  const scrollLineTo = async (gap) => {
    await meter.evaluate((m, gap) => {
      const t = m.querySelector(".track").getBoundingClientRect();
      scrollBy({ top: t.top + t.height / 2 - 2 - (innerHeight - gap), behavior: "instant" });
    }, gap);
    await page.waitForTimeout(300);
    return meter.getAttribute("class");
  };
  assert.match(await scrollLineTo(-3), /\barm\b/);  // not on screen yet: waiting
  assert.match(await scrollLineTo(6), /\bplay\b/);  // only just showing: drawing
});

await test("the History arrow changes color along with its bill's line", async () => {
  const page = await open({ url: "?show=law" });
  await page.setViewportSize({ width: 800, height: 400 });  // every line starts below the screen
  const card = page.locator("#list li.card:has(> .main > .meter.ok):has(.histtoggle)").last();
  const arrow = () => card.locator(".histtoggle").evaluate((b) => getComputedStyle(b, "::before").color);  // the word stays white
  await card.locator(".main > .meter").evaluate((m) => m.scrollIntoView({ block: "center", behavior: "instant" }));
  await page.waitForTimeout(100);
  assert.equal(await arrow(), "rgb(149, 117, 220)");  // --law: the line is still running purple
  await page.waitForTimeout(2500);
  assert.equal(await arrow(), "rgb(61, 214, 160)");  // --ok: became law
});

await test("History and View companion are white; the companion's arrow wears its line's color", async () => {
  const bills = structuredClone(BILLS);
  const own = bills.bills.find((b) => b.twin);
  const white = "rgb(236, 236, 237)";  // --ink
  const cases = [
    [{ stage: "law" }, "rgb(61, 214, 160)"],                        // --ok
    [{ stage: "first", rejected: true }, "rgb(255, 42, 74)"],       // --bad
    [{ stage: "second", vetoed: true }, "rgb(255, 154, 46)"],       // --session
    [{ stage: "committee" }, "rgb(149, 117, 220)"],                 // --law: still going
  ];
  for (const [state, arrow] of cases) {
    Object.assign(own, { stage: "committee", cleared: false, presented: false, vetoed: false, rejected: false });
    own.twin = { id: "s9001", number: "S. 9001", origin: "senate", title: "Twin", updated: "2026-11-02", tips: {}, congressUrl: "https://www.congress.gov/y", how: "text", ...state };
    const page = await open({ bills });
    const got = await page.$eval(`[id="${own.id}"] .twintoggle`, (b) => [getComputedStyle(b).color, getComputedStyle(b, "::before").color]);  // the words, the arrow
    assert.deepEqual(got, [white, arrow], JSON.stringify(state));
    assert.equal(await page.$eval("#list .histtoggle", (b) => getComputedStyle(b).color), white);
  }
  /* this bill became law, so its companion can no longer move: grey */
  Object.assign(own, { stage: "law" });
  const page = await open({ bills });
  assert.equal(await page.$eval(`[id="${own.id}"] .twintoggle`, (b) => getComputedStyle(b, "::before").color), "rgb(125, 128, 135)");  // --gone
});

/* After January 3, 2027: the 119th Congress stays up beside the 120th */
const NEXT = "2027-02-10T12:00:00Z";
const own = (id, stage, extra = {}) => ({
  id, congress: id.startsWith("120-") ? 120 : 119, number: (id.includes("hres") ? "H.Res. " : id.includes("hr") ? "H.R. " : "S. ") + id.match(/\d+$/)[0],
  origin: id.includes("h") ? "house" : "senate", title: "Own bill " + id, summary: "", stage, updated: "2026-12-01", tips: {}, events: [],
  congressUrl: "https://www.congress.gov/x", ...extra,
});
const BOTH = { generatedAt: "2027-02-10T00:00:00Z", bills: [
  own("120-hr1", "committee", { updated: "2027-02-01" }), own("120-s4631", "introduced", { updated: "2027-01-05" }),
  own("hr1", "committee"), own("s4631", "first"), own("s2", "law"), own("hr3", "second", { cleared: true, presented: true, tips: { law: "Presented to the President, Dec 22, 2026." } }),
  own("hr4", "second", { cleared: true }), own("hr5", "first", { vetoed: true }), own("hr6", "committee", { rejected: true }),
  own("hres7", "first"), own("hres8", "committee"),
] };
const listOf = (congress, rows) => ({ ...INDEX, congress, bills: rows });
const both = (extra = {}) => open({
  now: NEXT, bills: BOTH,
  index: listOf(120, [["hr", 2, "Lighthouse Next Act", "2027-01-05", "Referred.", "introduced"]]),
  older: listOf(119, [["hr", 1, "Lighthouse Last Act", "2026-03-02", "Referred.", "introduced"],
                      ["hr", 9996, "Lighthouse Desk Act", "2026-12-30", "Presented to President.", "second"]]),
  ...extra,
});
const look = (page, id) => page.$eval(`[id="${id}"] .main > .meter`, (m) => ({
  gone: m.classList.contains("gone"), bad: m.classList.contains("bad"), waiting: !!m.querySelector(".node.wait"),
  pop: m.querySelector(".pop")?.textContent.replace(/\s/g, " ") || "", name: m.querySelector(".track").getAttribute("aria-valuetext"),
}));
const EXPIRED = "Expired when the 119th Congress ended";

await test("a 119th bill that never became law turns grey and says it expired", async () => {
  const page = await both();
  for (const id of ["hr1", "s4631", "hres8"]) {
    const got = await look(page, id);
    assert.deepEqual([got.gone, got.waiting, got.pop], [true, false, EXPIRED], id);
    assert.match(got.name, /, expired$/, id);
  }
  await page.hover('[id="hr1"] .main .hit[data-i="2"]');
  assert.match(await page.innerText("#tip"), new RegExp(EXPIRED));
});

await test("law, the President's desk, a veto, a vote down and an agreed resolution are not called expired", async () => {
  const page = await both();
  for (const id of ["s2", "hr3", "hr4", "hr5", "hr6", "hres7", "120-hr1", "120-s4631"]) {
    const got = await look(page, id);
    assert.equal(got.gone, false, id);
    assert.notEqual(got.pop, EXPIRED, id);
  }
  assert.equal((await look(page, "hr5")).bad, true);  // the veto can no longer be overridden
  assert.equal((await look(page, "hres7")).waiting, false);
  assert.equal((await look(page, "hr3")).waiting, true);
});

await test("before the Congress ends nothing has expired, and no Congress is named", async () => {
  const page = await open();
  assert.equal(await page.$("#list .congress"), null);
  assert.doesNotMatch(await page.innerText("main"), /expired/i);
});

await test("expired bills have their own count", async () => {
  const page = await both();
  assert.equal(await page.textContent('#tally [data-show="expired"]'), "3 expired");
  await page.click('#tally [data-show="expired"]');
  assert.deepEqual(await shownIds(page), ["hr1", "hres8", "s4631"]);
});

await test("a search for a number finds it in both Congresses, each labeled", async () => {
  const page = await both();
  await page.fill("#q", "hr 1");
  await page.waitForFunction(() => document.querySelectorAll("#list li.card").length === 2);
  const rows = await page.$$eval("#list li.card", (c) => c.map((x) => [x.id, x.querySelector(".congress").textContent, x.querySelector("a.origin").getAttribute("href")]));
  assert.deepEqual(rows.map((r) => r.slice(0, 2)).sort(), [["120-hr1", "120th Congress"], ["hr1", "119th Congress"]]);
});

await test("the last Congress's list and cards are searched too, shaped for their Congress", async () => {
  const card = { ...CARD, id: "hr9996", number: "H.R. 9996", origin: "house", title: "Lighthouse Desk Act", stage: "second", cleared: true, presented: true,
    status: "Presented to the President.", updated: "2026-12-30", listed: [{}, ["2026-12-30", "Presented to President."], null], twin: undefined };
  const page = await both({ cards: { congress: 120, bills: [] }, olderCards: { congress: 119, bills: [card] } });
  await page.fill("#q", "lighthouse");
  await page.waitForSelector("#hr9996 .sum");
  assert.equal((await look(page, "hr9996")).gone, false);
  assert.equal(await page.getAttribute("#hr9996 a.origin", "href"), "https://www.congress.gov/x");
});

await test("a bill on the President's desk that has no card yet is not expired", async () => {
  const page = await both();
  await page.fill("#q", "lighthouse desk");
  await page.waitForSelector("#hr9996");
  assert.equal((await look(page, "hr9996")).gone, false);
});

await test("a signed bill still waiting for its law number is not called expired", async () => {
  const page = await both({ older: listOf(119, [["hr", 9993, "Lighthouse Signed Act", "2027-01-02", "Signed by President.", "second"]]) });
  await search(page, "lighthouse");
  const got = await look(page, "hr9993");
  assert.deepEqual([got.gone, got.pop === EXPIRED], [false, false]);
});

await test("when the last Congress's list cannot be loaded, the search says so", async () => {
  const page = await both({ older: null });
  await page.fill("#q", "lighthouse");
  await page.waitForFunction(() => /could not load the 119th/i.test(document.getElementById("list").innerText));
  assert.ok(await page.$('[id="120-hr2"]'));
});

await test("a shared link still opens the 119th bill", async () => {
  const page = await both({ url: "#s4631" });
  await page.waitForFunction(() => {
    const top = document.getElementById("s4631").getBoundingClientRect().top;
    return top > -20 && top < 200;
  });
});

await test("an expired companion says so too", async () => {
  const bills = structuredClone(BOTH);
  bills.bills.find((b) => b.id === "hr1").twin = { id: "s9", number: "S. 9", origin: "senate", title: "Twin", stage: "committee", updated: "2026-11-02", tips: {}, congressUrl: "https://www.congress.gov/y", how: "text" };
  const page = await both({ bills });
  await page.click('[id="hr1"] .twintoggle');
  assert.equal((await page.textContent('[id="hr1"] .twin .pop')).replace(/\s/g, " "), EXPIRED);
});

await test("the list of every bill is downloaded only when someone searches", async () => {
  const asked = [];
  const page = await open({ asked });
  await page.waitForTimeout(300);
  assert.deepEqual(asked, []);
  await search(page, "lighthouse");
  assert.ok(asked.includes("index"));
});

await test("a search draws a bill the list marks as vetoed or law that way, whatever its latest action says", async () => {
  const note = "The Chair directed the Clerk to notify the Senate of the action of the House.";
  const page = await open({ index: { ...INDEX, fields: [...INDEX.fields, "veto"], bills: [
    ["hr", 9995, "Lighthouse Veto Act", "2026-01-08", note, "second", "veto"],
    ["hr", 9994, "Lighthouse Law Act", "2026-01-08", "Presented to President.", "law"],
  ] } });
  await search(page, "lighthouse");
  const stage = (id) => page.getAttribute(`#${id} .main .track`, "aria-valuetext");
  assert.equal(await stage("hr9995"), "Vetoed by the President");
  assert.equal(await stage("hr9994"), "Became law");
});

const intro = async (page) => (await page.textContent("main .asof")).replace(/\s+/g, " ");

await test("the page knows of a second Congress before it shows one of its bills", async () => {
  const page = await open({ bills: { ...BILLS, congresses: [120, 119] } });
  assert.match(await intro(page), /or the 120th Congress/);
});

await test("the line above the counts says how many bills are loaded", async () => {
  const page = await open();
  assert.match(await page.textContent("#tally .total"), /^\d+ bills loaded\. Search to load more\.$/);
});

/* Party colors follow the bill's own Congress: Republicans held both chambers in the 119th, Democrats the 120th */
const partyWord = (loc) => loc.evaluate((el) => { const b = el.querySelector("b"); return b && [b.textContent, b.className]; });
const passedBoth = (id) => own(id, "law", { tips: { first: "House passed the bill, Mar 2.", second: "Senate passed the bill, Mar 9.", law: "President signed, Mar 10." } });

await test("a 119th bill keeps 119th party colors when the data is from the 120th", async () => {
  const bills = { ...BOTH, bills: [passedBoth("hr1"), passedBoth("120-hr1")] };
  const page = await both({ bills });
  for (const [id, chamber] of [["hr1", "p-r"], ["120-hr1", "p-d"]]) {
    for (const [i, word, party] of [[2, "House", chamber], [3, "Senate", chamber], [4, "President", "p-r"]]) {
      await page.hover(`[id="${id}"] .main .hit[data-i="${i}"]`);
      assert.deepEqual(await partyWord(page.locator("#tip")), [word, party], `${id} station ${i}`);
    }
  }
});

await test("a popup's chamber takes the color of the party in control of the bill's Congress", async () => {
  const page = await both({ live: { checkedAt: "2027-02-10T00:00:00Z", results: [], bills: { "120-hr1": { note: "house vote expected" } } } });
  assert.deepEqual(await partyWord(page.locator('[id="120-hr1"] .main .pop')), ["House", "p-d"]);
});

const footer = async (page) => (await page.textContent("footer")).replace(/\s+/g, " ");

await test("the page names both Congresses once both are shown", async () => {
  const page = await both();
  assert.match(await intro(page), /a bill in the 119th Congress \(2025 to 2027\) or the 120th Congress \(2027 to 2029\) has travelled\./);
  assert.match(await footer(page), /The 119th Congress ended on January 3, 2027\. Its bills still in Congress then expired\. The 120th Congress ends on January 3, 2029\. Bills still in Congress then expire\. A bill on the President's desk/);
});

await test("with one Congress the page names only that one", async () => {
  const page = await open();
  assert.match(await intro(page), /a bill in the 119th Congress \(2025 to 2027\) has travelled\./);
  assert.match(await footer(page), /The 119th Congress ends on January 3, 2027\. Bills still in Congress then expire\. A bill on/);
  assert.doesNotMatch(await footer(page), /120th/);
});

/* Searching by the names people use */
const rows = (...list) => ({ ...INDEX, bills: list.map(([number, title, stage = "introduced", updated = "2026-03-01"]) => ["hr", number, title, updated, "Referred.", stage]) });
const results = async (page, q) => {
  await page.fill("#q", q);
  await page.waitForTimeout(400);  // the page searches once typing pauses
  return drawnIds(page);
};
const searching = async (options) => {
  const page = await open({ bills: { bills: [] }, ...options });
  await page.fill("#q", "warm up");
  await page.waitForFunction(() => !/searching the rest/i.test(document.getElementById("list").innerText));
  return page;
};

await test("an act is found by the initials of its title", async () => {
  const page = await searching({ index: rows([1, "National Defense Authorization Act for Fiscal Year 2026"], [2, "Infrastructure Investment and Jobs Act"], [3, "To amend the Nothing Done Act"]) });
  assert.deepEqual(await results(page, "NDAA"), ["hr1"]);
  assert.deepEqual(await results(page, "iija"), ["hr2"]);
});

await test("a bill is found by a nickname from names.json", async () => {
  const page = await searching({ index: rows([1, "Common Cents Act"], [2, "Other Act"]), names: { congress: 119, bills: { hr1: { names: ["penny act"] }, hr2: { names: [] } } } });
  assert.deepEqual(await results(page, "penny act"), ["hr1"]);
  assert.deepEqual(await results(page, "Penny"), ["hr1"]);
});

await test("a common name finds what its official words find", async () => {
  const page = await searching({ index: rows([1, "Lower Costs under the Affordable Care Act"], [2, "Affordable Housing Act"]), common: { obamacare: "affordable care act" } });
  assert.deepEqual(await results(page, "Obamacare"), ["hr1"]);
});

await test("words match in any order, each from the start of a word", async () => {
  const page = await searching({ index: rows([1, "Health Insurance Premium Relief Act"], [2, "Premium Health Act"], [3, "Unhealthy Premiums Act"]) });
  assert.deepEqual((await results(page, "health premium")).sort(), ["hr1", "hr2"]);
});

await test("named acts come first, the furthest along first, and bills to amend something come last", async () => {
  const page = await searching({ index: rows(
    [1, "To amend the Water Act", "law", "2026-12-01"], [2, "Providing for consideration of the water bill", "first"],
    [3, "Water Supply Act", "introduced", "2026-12-01"], [4, "Water Quality Act of 2025", "law"], [5, "A bill to amend water law", "introduced"]) });
  assert.deepEqual(await results(page, "water"), ["hr4", "hr3", "hr2", "hr1", "hr5"]);
});

await test("the whole word ranks above the same letters inside another word", async () => {
  const page = await searching({ index: rows([1, "Vacancy Act", "law"], [2, "Lower Costs under the Affordable Care Act"]), common: { aca: "affordable care act" } });
  assert.deepEqual(await results(page, "aca"), ["hr2", "hr1"]);
});

await test("what a common name stands for comes before a title that merely has those initials", async () => {
  const page = await searching({ index: rows([1, "American Citizenship Act", "law"], [2, "Lower Costs under the Affordable Care Act"]), common: { aca: "affordable care act" } });
  assert.deepEqual(await results(page, "aca"), ["hr2", "hr1"]);
});

await test("an apostrophe or a dotted abbreviation does not turn into one-letter beginnings", async () => {
  const page = await searching({ index: rows([1, "Women's Health Act"], [2, "Women and Health Savings Act"], [3, "U.S. Ports Act"], [4, "Uniform Safety Ports Act"]) });
  assert.deepEqual(await results(page, "women's health"), ["hr1"]);
  assert.deepEqual(await results(page, "u.s. ports"), ["hr3"]);
});

await test("words of the official long title are found, ranked like a summary match", async () => {
  const bill = (id, title, extra) => ({ id, number: "H.R. " + id.slice(2), origin: "house", title, stage: "introduced", updated: "2026-03-01", status: "Referred.", tips: {}, events: [], congressUrl: "https://www.congress.gov/x", ...extra });
  const page = await open({ bills: { bills: [bill("hr1", "Other Act", { longTitle: "To protect coastal lighthouses." }), bill("hr2", "Coastal Lighthouses Act")] }, index: rows() });
  assert.deepEqual(await results(page, "coastal lighthouses"), ["hr2", "hr1"]);
  assert.deepEqual(await results(page, "lighthouses protect"), ["hr1"]);
});

await browser.close();
process.exit(failed ? 1 : 0);
