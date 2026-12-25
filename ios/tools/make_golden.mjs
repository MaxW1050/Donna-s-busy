// Records what the real web page shows for every bill, so the iPhone app's display rules can be checked against it.
//
//   node ios/tools/make_golden.mjs            # render the page from the test fixtures, write golden.json
//   node ios/tools/make_golden.mjs --refresh  # first copy data/*.json into the fixtures
//   node ios/tools/make_golden.mjs --set edge # Fixtures/edge/*.json (rarer states: vetoes, rejected, a scheduled
//                                             # vote, a chamber in session) -> Fixtures/golden-edge.json
//   node ios/tools/make_golden.mjs --set expired  # Fixtures/expired/*.json, seen after the 119th Congress has ended,
//                                             # with 120th bills beside it -> Fixtures/golden-expired.json
//
// The page is rendered from a temporary copy of the site whose data files are rebuilt from the fixture JSON, with the
// clock fixed (NOW) in Eastern time, so the result never depends on when it runs. Output: Fixtures/golden.json.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const FIXTURES = join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures");
const SET = process.argv.includes("--set") ? process.argv[process.argv.indexOf("--set") + 1] : "";
const FIX = SET ? join(FIXTURES, SET) : FIXTURES;
const OUT = join(FIXTURES, SET ? `golden-${SET}.json` : "golden.json");
const NOW = SET === "expired" ? "2027-02-10T20:00:00Z" : "2026-12-20T20:00:00Z";
const FILES = { bills: "window.TRACKER = ", live: "window.LIVE = ", buzz: "window.BUZZ = " };
const SEARCHES = SET === "expired" ? [] : [  // search is not what that set is for
  { q: "farm", chamber: "all" }, { q: "hr2347", chamber: "all" }, { q: "s. 4631", chamber: "all" },
  { q: "SEQUOIA", chamber: "all" }, { q: "", chamber: "senate" }, { q: "act", chamber: "house" }, { q: "zzz", chamber: "all" },
  /* initials, a nickname, a common name, words in any order */
  { q: "efta", chamber: "all" }, { q: "snow forecasting", chamber: "all" }, { q: "farm bill", chamber: "all" },
  { q: "security farm", chamber: "all" },
];

const NAME_FILES = SET ? [] : ["names", "common_names"];  // what search knows bills by, fetched when someone searches
if (process.argv.includes("--refresh") && !SET) {
  for (const name of [...Object.keys(FILES), ...NAME_FILES]) cpSync(join(ROOT, "data", name + ".json"), join(FIX, name + ".json"));
}

const site = mkdtempSync(join(tmpdir(), "golden-"));
for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
mkdirSync(join(site, "data"));
for (const [name, prefix] of Object.entries(FILES)) {
  writeFileSync(join(site, "data", name + ".js"), prefix + readFileSync(join(FIX, name + ".json"), "utf8").trim() + ";\n");
}

const browser = await chromium.launch();
const context = await browser.newContext({ timezoneId: "America/New_York", locale: "en-US", viewport: { width: 1000, height: 900 } });
await context.route(/^https?:/, (route) => {
  const name = NAME_FILES.find((n) => route.request().url().endsWith("/data/" + n + ".json"));
  if (!name) return route.abort();  // no full bill list: a search covers the fixtures' bills only
  return route.fulfill({ body: readFileSync(join(FIX, name + ".json")), contentType: "application/json", headers: { "access-control-allow-origin": "*" } });
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
await page.clock.setFixedTime(new Date(NOW));
await page.goto("file://" + join(site, "index.html"));
await page.waitForSelector("#list li.card");

const golden = await page.evaluate(async ({ NOW, SEARCHES }) => {
  const nb = (s) => s.replace(/\u202f/g, "\u00a0");
  const num = (s) => Number(String(s).replace(/[^\d.]/g, ""));

  /* Text with markup -> lines of runs. <br> starts a line; .who spans and <b> carry a party; <a> is left out. */
  function lines(el) {
    const out = [[]];
    const push = (text, party = null, bold = false, live = false) => {
      const line = out[out.length - 1], last = line[line.length - 1];
      text = nb(text);
      if (!text) return;
      if (last && last.party === party && last.bold === bold && last.live === live) last.text += text;
      else line.push({ text, party, bold, live });
    };
    const partyOf = (n) => n.classList.contains("p-r") ? "r" : n.classList.contains("p-d") ? "d" : null;
    for (const n of el.childNodes) {
      if (n.nodeType === Node.TEXT_NODE) push(n.textContent);
      else if (n.nodeName === "BR") out.push([]);
      else if (n.nodeName === "A") continue;
      else if (n.nodeName === "B") push(n.textContent, partyOf(n), true, n.classList.contains("live"));
      else push(n.textContent, partyOf(n), false, n.classList.contains("live"));
    }
    return out;
  }
  /* One line of text, plus the source link it ends with (if any), with the space before the link dropped */
  function item(el) {
    const a = el.querySelector(":scope > a");
    const runs = lines(el)[0];
    if (a && runs.length) runs[runs.length - 1].text = runs[runs.length - 1].text.replace(/\s+$/, "");
    return { runs: runs.filter((r) => r.text), source: a ? { label: a.textContent, url: a.getAttribute("href") } : null };
  }

  const tip = document.getElementById("tip");
  function meter(m) {
    const track = m.querySelector(".track");
    const fill = parseFloat(m.querySelector(".fill").style.width);
    const nodes = [...m.querySelectorAll(".track > .node")];
    const labels = [...m.querySelectorAll(".scale span")];
    const hits = [...m.querySelectorAll(".hit")];
    const stations = nodes.map((n, i) => {
      const c = n.classList;
      hits[i].dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      const shown = !tip.hidden ? lines(tip) : null;
      return {
        state: c.contains("gone-stop") ? "goneStop" : c.contains("stop") ? (c.contains("dead") ? "stopDead" : "stop") : c.contains("wait") ? (c.contains("stalled") ? "stalled" : "wait") : c.contains("done") ? "done" : "pending",
        final: c.contains("fin"),
        label: labels[i].textContent,
        labelDone: labels[i].classList.contains("done"),
        labelCurrent: labels[i].classList.contains("cur"),
        hasTip: !hits[i].classList.contains("none"),
        a11y: nb(hits[i].getAttribute("aria-label")),
        at: parseFloat(n.style.getPropertyValue("--at")),
        tip: shown,
      };
    });
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    const pop = track.querySelector(".pop");
    return {
      step: nodes.filter((n) => n.classList.contains("done")).length,
      reach: Math.round(fill / 20),
      percent: Number(track.getAttribute("aria-valuenow")),
      outcome: m.classList.contains("ok") ? "ok" : m.classList.contains("bad") ? "bad" : m.classList.contains("veto") ? "veto" : "",
      stageName: track.getAttribute("aria-valuetext"),
      duration: parseFloat(m.style.getPropertyValue("--dur")),
      stations,
      popup: pop ? { station: Math.round(parseFloat(pop.style.left) / 20 - 0.5), runs: lines(pop)[0] } : null,
    };
  }

  const read = (card) => {
    const toggle = card.querySelector(".twintoggle");
    let twin = null;
    if (toggle) {
      toggle.click();
      const head = card.querySelector(".twinhead");
      const path = card.querySelector(".mergesvg path");
      twin = {
        number: head.querySelector(".num").textContent,
        linked: !!head.querySelector(".twinlink"),
        reached: !!(path && path.classList.contains("on")),
        meter: meter(card.querySelector(".twin .meter")),
      };
    }
    const act = card.querySelector(".now .act");
    return {
      id: card.id,
      header: {
        number: card.querySelector(".top .num").textContent,
        originLabel: card.querySelector(".top .origin").textContent,
        url: card.querySelector(".top .origin").getAttribute("href"),
        congress: card.querySelector(".top .congress")?.textContent,
        title: card.querySelector("h2").textContent,
        summary: card.querySelector(".sum") ? lines(card.querySelector(".sum"))[0] : [],
        longTitle: card.querySelector(".longtitle")?.textContent,
      },
      news: [...card.querySelectorAll(".news li")].map((li) => ({
        label: li.querySelector(".outlet").textContent, title: li.querySelector("a").textContent, url: li.querySelector("a").getAttribute("href"),
      })),
      meter: meter(card.querySelector(".main > .meter")),
      twin,
      latest: act ? { date: card.querySelector(".now time").textContent, ...item(act) } : null,
      history: [...card.querySelectorAll(".hist li")].map((li) => {
        const time = li.querySelector("time");
        const clone = li.cloneNode(true);
        clone.querySelector("time").remove();
        return { date: time.textContent, ...item(clone), ...(li.classList.contains("unofficial") && { unofficial: true }) };
      }),
    };
  };
  /* The page opens on a short list, so every card is read through the counts, one status at a time */
  const byId = new Map();
  for (const key of [...document.querySelectorAll("#tally .parts button")].map((b) => b.dataset.show)) {
    document.querySelector(`#tally [data-show="${key}"]`).click();
    for (const card of document.querySelectorAll("#list li.card")) byId.set(card.id, read(card));
  }
  document.querySelector("#tally .total button").click();
  /* no count holds a bill that has not passed a chamber, so read those from Recently moved */
  const sortBy = document.getElementById("sort");
  sortBy.value = "updated"; sortBy.dispatchEvent(new Event("change"));
  for (const card of document.querySelectorAll("#list li.card")) if (!byId.has(card.id)) byId.set(card.id, read(card));
  sortBy.value = "buzz"; sortBy.dispatchEvent(new Event("change"));
  /* by headlines, then progress, so the file does not reshuffle with the order the counts were read in */
  const heard = window.BUZZ?.counts || {};
  const bills = window.TRACKER.bills.filter((b) => byId.has(b.id)).map((b) => byId.get(b.id))
    .sort((a, b) => (heard[b.id] || 0) - (heard[a.id] || 0) || b.meter.percent - a.meter.percent);

  const ids = () => [...document.querySelectorAll("#list li.card")].map((c) => c.id);
  const set = (id, v) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event(id === "q" ? "input" : "change")); };
  const order = {};
  for (const o of document.getElementById("sort").options) { set("sort", o.value); order[o.value] = ids(); }
  set("sort", "buzz");
  const searches = [];
  for (const s of SEARCHES) {
    set("chamber", s.chamber); set("q", s.q);
    await new Promise((done) => setTimeout(done, 200));  // the page searches once typing pauses
    searches.push({ ...s, ids: ids() });
  }

  const TALLY_KEYS = { "voted down": "rejected", "expired": "expired", "vetoed by the President": "vetoed", "became law": "law", "sent or cleared to the President": "cleared",
    "passed both chambers": "second", "passed at least one chamber": "first" };
  const tally = document.getElementById("tally");
  return {
    now: NOW,
    congresses: document.getElementById("congresses").textContent,
    congressEnds: document.getElementById("congress-ends").textContent,
    steps: [...document.querySelectorAll("#key li")].map((li) => ({
      name: li.querySelector("strong").textContent.replace(/\.$/, ""),
      desc: li.querySelector("span").textContent.replace(li.querySelector("strong").textContent, "").trim(),
    })),
    tally: {
      total: num(tally.querySelector(".total b").textContent),
      whole: tally.querySelector(".total").textContent.includes("introduced"),
      parts: [...tally.querySelectorAll(".parts > button")].map((s) => ({
        key: TALLY_KEYS[s.textContent.replace(s.querySelector("b").textContent, "").trim()], count: num(s.querySelector("b").textContent), label: s.textContent.replace(s.querySelector("b").textContent, "").trim(),
      })),
    },
    order,
    searches,
    bills,
  };
}, { NOW, SEARCHES });

await browser.close();
rmSync(site, { recursive: true, force: true });
if (errors.length) { console.error("The page raised errors:\n" + errors.join("\n")); process.exit(1); }
writeFileSync(OUT, JSON.stringify(golden, null, 1) + "\n");
console.log(`Wrote ${OUT.split("/").pop()}: ${golden.bills.length} bills, ${golden.bills.filter((b) => b.twin).length} companions.`);
