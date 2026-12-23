import test from "node:test";
import assert from "node:assert/strict";
import { suggest, MAX_BILLS } from "../src/names.js";
import worker from "../src/index.js";

const bills = (n) => Array.from({ length: n }, (_, i) => ({ id: "hr" + i, title: "Farm Act", summary: "A farm bill." }));
const model = (...answers) => ({ calls: [], run(name, input) {
  this.calls.push(input);
  const a = answers[Math.min(this.calls.length, answers.length) - 1];
  if (a instanceof Error) throw a;
  return Promise.resolve({ response: a });
} });

test("each bill gets the names the model gives, as a list or as text", async () => {
  const ai = model(["farm bill"], '["defense bill"]', "no idea");
  assert.deepEqual(await suggest(ai, bills(3)), { hr0: ["farm bill"], hr1: ["defense bill"], hr2: [] });
  assert.match(ai.calls[0].messages[1].content, /Title: Farm Act/);
});

test("a model that stops answering leaves the rest for next time", async () => {
  assert.deepEqual(await suggest(model(["farm bill"], new Error("out of neurons")), bills(3)), { hr0: ["farm bill"] });
});

test("one request asks about only so many bills", async () => {
  const ai = model([]);
  await suggest(ai, bills(MAX_BILLS + 5));
  assert.equal(ai.calls.length, MAX_BILLS);
});

test("only the repository's job may ask for names", async () => {
  const env = { AI: model(["farm bill"]) };
  const res = await worker.fetch(new Request("https://w/names", { method: "POST", body: JSON.stringify({ bills: bills(1) }) }), env);
  assert.equal(res.status, 401);
  assert.equal(env.AI.calls.length, 0);
});

test("one bill the model fails on does not block the rest", async () => {
  const ai = model(["farm bill"], new Error("bad input"), ["defense bill"]);
  assert.deepEqual(await suggest(ai, bills(3)), { hr0: ["farm bill"], hr2: ["defense bill"] });
});
