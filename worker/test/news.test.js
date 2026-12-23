import test from "node:test";
import assert from "node:assert/strict";
import { parseFeed, matcher, claims } from "../src/news.js";
import { fixture } from "./util.js";

const BILLS = [
  { id: "hr11270", number: "H.R. 11270", title: "Farm, Food, and National Security Act of 2026", aliases: ["farm bill"] },
  { id: "hr1", number: "H.R. 1", title: "A Big Act of 2026" },
];
const m = matcher(BILLS);
const read = (title, url = "https://x.test/news/a") => claims({ title, url }, m).map((c) => `${c.bill} ${c.chamber} ${c.outcome}`);

test("a plain report of final passage counts", () => {
  assert.deepEqual(read("House passes farm bill"), ["hr11270 house passed"]);
  assert.deepEqual(read("Senate Republicans approve H.R. 11270 in late vote"), ["hr11270 senate passed"]);
  assert.deepEqual(read("Farm bill clears Senate"), ["hr11270 senate passed"]);
  assert.deepEqual(read("Farm bill passed by the House, 220-210"), ["hr11270 house passed"]);
  assert.deepEqual(read("House easily passes farm bill, sends it to the White House"), ["hr11270 house passed"]);
});

test("a plain report of defeat counts", () => {
  assert.deepEqual(read("Senate rejects farm bill"), ["hr11270 senate rejected"]);
  assert.deepEqual(read("House fails to pass farm bill"), ["hr11270 house rejected"]);
  assert.deepEqual(read("House votes down farm bill"), ["hr11270 house rejected"]);
});

test("talk about a vote to come does not count", () => {
  for (const t of ["House expected to pass farm bill", "House set to pass farm bill today", "Senate may pass farm bill",
    "Senate will pass farm bill, Thune says", "House votes to pass farm bill?", "Before House passes farm bill, a fight",
    "Speaker wants the House to pass farm bill", "If Senate passes farm bill, what next"]) assert.deepEqual(read(t), [], t);
});

test("procedural votes, committees and opinion do not count", () => {
  for (const t of ["Senate passes cloture on farm bill", "Senate advances farm bill", "House passes rule for farm bill",
    "House committee passes farm bill", "Senate passes motion to proceed to farm bill", "Senate passes amendment to farm bill",
    "Opinion: House passes farm bill and shames itself", "Why the House passed the farm bill", "Analysis: Senate rejects farm bill"]) assert.deepEqual(read(t), [], t);
  assert.deepEqual(read("House passes farm bill", "https://x.test/opinion/a"), []);
});

test("the headline must name the bill, the chamber and the outcome", () => {
  assert.deepEqual(read("House passes budget"), []);
  assert.deepEqual(read("Congress passes farm bill"), []);
  assert.deepEqual(read("White House approves of farm bill"), []);
  assert.deepEqual(read("House debates farm bill"), []);
  assert.deepEqual(read("House passes H.R. 1"), [], "low numbers match too much");
});

test("an outcome about the other chamber is not credited to this one", () => {
  assert.deepEqual(read("Senate takes up farm bill the House passed in June"), []);
});

test("feeds: RSS with Google's outlet ending, Atom, and dates", () => {
  const g = parseFeed(fixture("rss/sample_google_news.xml"));
  assert.equal(g[0].title, "Senate passes farm bill");
  assert.equal(g[0].published, Date.parse("2026-12-18T20:00:00Z"));
  assert.ok(parseFeed(fixture("rss/sample_atom.xml")).every((i) => i.title && i.published));
  assert.equal(parseFeed("<rss><channel><item><title>No date</title></item></channel></rss>")[0].published, 0);
});

test("headlines with CDATA and entities are read", () => {
  const [i] = parseFeed('<rss><item><title><![CDATA[House passes &#8216;farm bill&#8217; ]]></title><link>https://a.test/1</link><pubDate>Fri, 18 Dec 2026 20:00:00 GMT</pubDate></item></rss>');
  assert.equal(i.title, "House passes \u2018farm bill\u2019");
  assert.equal(i.url, "https://a.test/1");
});
