import test from "node:test";
import assert from "node:assert/strict";
import { parseHouse, eastern } from "../src/house.js";
import { fixture, act, day, at } from "./util.js";

const IDS = [["hr185", "H.R. 185"], ["hr11244", "H.R. 11244"], ["s6019", "S. 6019"], ["hr1144", "H.R. 1144"]];
const ORDERED = "At the conclusion of debate, the Yeas and Nays were demanded and ordered. Pursuant to the provisions of clause 8, rule XX, the Chair announced that further proceedings on the motion would be postponed.";
const UNFINISHED = "Considered as unfinished business. H.R. 1 &#8212; \"<b>To do a thing</b>.\"";
const passed = (n) => `On motion to suspend the rules and pass the bill Agreed to by the Yeas and Nays: (2/3 required): 376 - 44 <a href="x">(Roll no. ${n})</a>.`;

test("eastern time becomes a moment, in winter and summer", () => {
  assert.equal(eastern("20261216T23:12:12"), Date.parse("2026-12-16T23:12:12-05:00"));
  assert.equal(eastern("20260701T09:00"), Date.parse("2026-07-01T09:00:00-04:00"));
});

test("an ordered and postponed vote is listed", () => {
  const h = parseHouse(day([act("14:00:00", ORDERED, "H.R. 1144")]), IDS, at("14:05:00"));
  assert.deepEqual(h.votes.map((v) => [v.bill, v.state, v.since]), [["hr1144", "ordered", at("14:00:00")]]);
  assert.equal(h.pending, 1);
  assert.equal(h.series, false);
});

test("a vote taken up as unfinished business is under way, and its result is due", () => {
  const xml = day([act("14:00:00", ORDERED, "H.R. 1144"), act("18:00:00", UNFINISHED, "H.R. 1144")]);
  const h = parseHouse(xml, IDS, at("18:01:00"));
  assert.equal(h.votes[0].state, "underway");
  assert.equal(h.series, true);
  assert.equal(h.dueAt, at("18:05:00"), "five minutes when the series has no gaps yet");
});

test("the next result is expected after the usual gap in the series", () => {
  const xml = day([
    act("17:00:00", ORDERED, "H.R. 11244"), act("17:01:00", ORDERED, "S. 6019"), act("17:02:00", ORDERED, "H.R. 1144"),
    act("18:00:00", passed(1), "H.R. 1"), act("18:02:00", passed(2), "H.R. 2"), act("18:04:00", passed(3), "H.R. 3"),
  ]);
  const h = parseHouse(xml, IDS, at("18:05:00"));
  assert.equal(h.series, true);
  assert.equal(h.dueAt, at("18:06:00"));
});

test("a series that went quiet is over", () => {
  const h = parseHouse(day([act("17:00:00", ORDERED, "H.R. 1144"), act("18:00:00", passed(1), "H.R. 2")]), IDS, at("19:00:00"));
  assert.equal(h.series, false);
  assert.equal(h.pending, 1);
});

test("a result closes the vote and counts as passage", () => {
  const h = parseHouse(day([act("14:00:00", ORDERED, "H.R. 1144"), act("18:00:00", passed(9), "H.R. 1144")]), IDS, at("18:01:00"));
  assert.deepEqual(h.votes, []);
  assert.equal(h.results.hr1144.passed, true);
  assert.equal(h.results.hr1144.final, true);
  assert.equal(h.results.hr1144.chamber, "House");
  assert.match(h.results.hr1144.note, /^House passed 376-44, Dec 16$/);
});

test("a failed suspension is not a final no", () => {
  const h = parseHouse(day([act("18:00:00", "On motion to suspend the rules and pass the bill Failed by the Yeas and Nays: (2/3 required): 216 - 208 (Roll no. 5).", "H.R. 1144")]), IDS, at("18:01:00"));
  assert.equal(h.results.hr1144.passed, false);
  assert.equal(h.results.hr1144.final, false);
});

test("procedural votes are not results", () => {
  const xml = day([act("18:00:00", "On motion to recommit Failed by the Yeas and Nays: 200 - 220 (Roll no. 6).", "H.R. 1144"),
    act("18:01:00", "On agreeing to the amendment Agreed to by voice vote.", "H.R. 1144")]);
  assert.deepEqual(parseHouse(xml, IDS, at("18:02:00")).results, {});
});

test("a saved day file: notes, results and the next meeting", () => {
  const h = parseHouse(fixture("live/house_20261216.xml"), IDS, at("23:59:00"));
  assert.equal(h.finished, true);
  assert.equal(h.next, "2026-12-17T09:00:00-05:00");
  assert.equal(h.results.s6019.passed, true);
  assert.equal(h.results.hr1144.passed, true);
  assert.equal(h.notes.hr185.chamber, "House");
  assert.match(h.notes.hr185.note, /Dec 16$/);
});
