import test from "node:test";
import assert from "node:assert/strict";
import { jobsDue, startDue } from "../src/timer.js";
import worker from "../src/index.js";

const at = (iso) => Date.parse(iso + "Z");
const due = (iso) => jobsDue(at(iso)).sort();
// December 2026: the 23rd is a Wednesday, the 26th a Saturday, the 28th a Monday

test("the floor job starts every 5 minutes on a weekday, 8 a.m. to midnight Eastern", () => {
  assert.deepEqual(due("2026-12-23T13:05:00"), ["poll-live.yml"]);
  assert.deepEqual(due("2026-12-23T23:55:00"), ["poll-live.yml"]);
  assert.deepEqual(due("2026-12-26T04:55:00"), ["poll-live.yml"]);   // Friday evening, Saturday in UTC
  assert.deepEqual(due("2026-12-23T12:55:00"), []);
  assert.deepEqual(due("2026-12-23T05:05:00"), []);
  assert.deepEqual(due("2026-12-23T13:04:00"), []);
});

test("at the weekend the floor job starts every 15 minutes", () => {
  assert.deepEqual(due("2026-12-26T13:05:00"), []);
  assert.deepEqual(due("2026-12-26T13:15:00"), ["poll-live.yml"]);
  assert.deepEqual(due("2026-12-28T04:45:00"), ["poll-live.yml"]);   // Sunday evening, Monday in UTC
  assert.deepEqual(due("2026-12-28T04:50:00"), []);
  assert.deepEqual(due("2026-12-28T13:05:00"), ["poll-live.yml"]);
});

test("the other jobs keep the times their workflows had", () => {
  assert.deepEqual(due("2026-12-23T06:00:00"), ["update-bills.yml"]);
  assert.deepEqual(due("2026-12-23T06:30:00"), ["update-bills.yml"]);
  assert.deepEqual(due("2026-12-23T06:07:00"), ["update-cards.yml"]);
  assert.deepEqual(due("2026-12-23T06:17:00"), ["poll-buzz.yml"]);
  assert.deepEqual(due("2026-12-23T08:41:00"), ["update-index.yml"]);
  assert.deepEqual(due("2026-12-23T06:41:00"), []);
  assert.deepEqual(due("2026-12-23T14:00:00"), ["poll-live.yml", "update-bills.yml"]);
});

test("a day has the number of starts the schedules ask for", () => {
  const count = {};
  for (let m = 0; m < 24 * 60; m++) for (const j of jobsDue(at("2026-12-23T00:00:00") + m * 60000)) count[j] = (count[j] || 0) + 1;
  assert.deepEqual(count, { "poll-live.yml": 192, "update-bills.yml": 48, "update-cards.yml": 24, "poll-buzz.yml": 24, "update-index.yml": 6 });
});

test("each due job is started on main, and one that fails does not stop the next", async () => {
  const asked = [];
  const fetcher = async (url, init) => {
    asked.push([url, JSON.parse(init.body).ref, init.headers.Authorization]);
    if (url.includes("poll-live")) throw new Error("no answer");
    return new Response(null, { status: 204 });
  };
  await startDue({ GH_TOKEN: "t" }, at("2026-12-23T14:00:00"), fetcher);
  const base = "https://api.github.com/repos/MaxW1050/Donna-s-busy/actions/workflows/";
  assert.deepEqual(asked.sort(), [
    [base + "poll-live.yml/dispatches", "main", "Bearer t"],
    [base + "update-bills.yml/dispatches", "main", "Bearer t"],
  ]);
});

test("without the GitHub key nothing is started", async () => {
  await startDue({}, at("2026-12-23T14:00:00"), async () => assert.fail("asked GitHub"));
});

test("Cloudflare's minute timer starts the jobs even if the watcher cannot be woken", async (t) => {
  const asked = [];
  t.mock.method(globalThis, "fetch", async (url) => { asked.push(url.split("/").at(-2)); return new Response(null, { status: 204 }); });
  const env = { GH_TOKEN: "t", WATCHER: { idFromName: () => 1, get: () => ({ fetch: async () => { throw new Error("down"); } }) } };
  await assert.rejects(worker.scheduled({ scheduledTime: at("2026-12-23T06:17:00") }, env), /down/);
  assert.deepEqual(asked, ["poll-buzz.yml"]);
});
