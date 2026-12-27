import test from "node:test";
import assert from "node:assert/strict";
import { Watcher } from "../src/watcher.js";
import { allowed } from "../src/auth.js";
import { publish } from "../src/publish.js";
import worker from "../src/index.js";
import { act, day, at } from "./util.js";

const ORDERED = "At the conclusion of debate, the Yeas and Nays were demanded and ordered. Pursuant to the provisions of clause 8, rule XX, the Chair announced that further proceedings on the motion would be postponed.";
const BILLS = { bills: [{ id: "hr11270", number: "H.R. 11270", origin: "house", stage: "committee", title: "Farm Act of 2026", congress: 119 }] };
const FEEDS = { feeds: ["The Hill", "UPI"].map((name) => ({ name, url: "https://feed.test/" + name.replace(" ", "") })).concat({ name: "Reuters", url: "https://news.google.com/x" }) };
const rss = (title) => `<rss><item><title>${title}</title><pubDate>Wed, 16 Dec 2026 19:10:00 GMT</pubDate></item></rss>`;

function world(over = {}) {
  const calls = [], w = { now: at("14:05:00"), calls, alarm: null, saved: new Map(), ...over };
  w.fetch = async (url, init = {}) => {
    url = String(url);
    calls.push({ url, init });
    const answer = w.answer?.(url);
    if (answer) return answer;
    if (url.endsWith("data/bills.json")) return Response.json(BILLS);
    if (url.endsWith("data/feeds.json")) return Response.json(FEEDS);
    if (url.includes("/floor/20261216.xml")) return new Response(day([act("14:00:00", ORDERED, "H.R. 11270")]), { headers: { etag: '"a"' } });
    if (url.includes("/floor/")) return new Response("", { status: 404 });
    if (url.startsWith("https://feed.test/")) return new Response(rss("House passes Farm Act"));
    return new Response("{}");
  };
  w.ctx = { storage: {
    get: async (k) => w.saved.get(k), put: async (k, v) => void w.saved.set(k, structuredClone(v)),
    getAlarm: async () => w.alarm, setAlarm: async (t) => { w.alarm = t; },
  } };
  w.watcher = (env = {}) => new Watcher(w.ctx, env, { fetch: w.fetch, now: () => w.now });
  w.asked = (part) => calls.filter((c) => c.url.includes(part)).length;
  return w;
}
const liveOf = async (watcher) => (await watcher.fetch(new Request("https://w/live.json"))).json();

test("a check reads the record and the news, writes the file and sets the next check", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.alarm();
  const live = await liveOf(watcher);
  assert.equal(live.votes[0].bill, "hr11270");
  assert.equal(live.reports[0].outcome, "passed");
  assert.equal(w.alarm, w.now + 120e3, "a vote is ordered and postponed");
  assert.equal(w.asked("google"), 0, "AP and Reuters are never read from Cloudflare");
  assert.equal(w.asked("dispatches"), 0, "no token, no job");
});

test("a bill the history shows as voted down for good is known to be", async () => {
  const w = world({ answer: (url) => url.endsWith("data/bills.json") ? Response.json({ bills: [{ ...BILLS.bills[0], rejected: true }] }) : undefined });
  const watcher = w.watcher();
  await watcher.alarm();
  assert.deepEqual((await liveOf(watcher)).reports, []);
});

test("news feeds are read at their own pace, not every check", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.alarm();
  w.now += 120e3;
  await watcher.alarm();
  assert.equal(w.asked("/TheHill"), 1, "every 5 minutes while only ordered");
  w.now += 180e3;
  await watcher.alarm();
  assert.equal(w.asked("/TheHill"), 2);
});

test("a feed that refuses is left alone for longer, and the others carry on", async () => {
  const w = world({ answer: (url) => url.includes("/UPI") ? new Response("", { status: 429 }) : null });
  const watcher = w.watcher();
  for (let i = 0; i < 3; i++) { await watcher.alarm(); w.now += 300e3; }
  assert.equal(w.asked("/UPI"), 1);
  assert.equal(w.asked("/TheHill"), 3);
});

test("a source that fails keeps what was last read", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.alarm();
  w.answer = () => new Response("", { status: 500 });
  w.now += 600e3;
  await watcher.alarm();
  assert.equal((await liveOf(watcher)).votes.length, 1);
  assert.ok(w.alarm > w.now);
});

test("the GitHub job is started while a vote is expected", async () => {
  const w = world(), watcher = w.watcher({ GH_TOKEN: "t" });
  await watcher.alarm();
  w.now += 120e3;
  await watcher.alarm();
  assert.equal(w.asked("watcher-read.yml/dispatches"), 1, "once in 5 minutes");
});

test("what the GitHub job sends is added", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.alarm();
  w.now += 600e3;
  const res = await watcher.fetch(new Request("https://w/ingest", { method: "POST", body: JSON.stringify({
    senate: { next: "2026-12-17T10:00:00-05:00", notes: {}, results: {} },
    wires: [{ feed: "Associated Press", title: "House passes Farm Act", url: "u", published: "Wed, 16 Dec 2026 19:12:00 GMT" }],
  }) }));
  assert.equal(res.status, 200);
  const live = await liveOf(watcher);
  assert.deepEqual(live.reports[0].outlets, ["The Hill", "UPI", "AP"]);
  assert.equal(live.senateNext, "2026-12-17T10:00:00-05:00");
});

test("the timer starts a stopped watcher and leaves a running one alone", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.fetch(new Request("https://w/ensure", { method: "POST" }));
  assert.equal(w.alarm, w.now);
  w.alarm = 5;
  await watcher.fetch(new Request("https://w/ensure", { method: "POST" }));
  assert.equal(w.alarm, 5);
});

test("outside, only the live file can be read and only the GitHub job can send", async () => {
  const seen = [];
  const env = { WATCHER: { idFromName: () => 1, get: () => ({ fetch: async (r) => { seen.push(new URL(r.url).pathname); return new Response("{}"); } }) } };
  const ask = (path, init) => worker.fetch(new Request("https://w" + path, init), env);
  const live = await ask("/live.json");
  assert.equal(live.headers.get("access-control-allow-origin"), "*");
  assert.equal((await ask("/ensure", { method: "POST" })).status, 404);
  assert.equal((await ask("/ingest", { method: "POST", body: "{}" })).status, 401);
  assert.deepEqual(seen, ["/live.json"]);
});

test("a send is accepted only with GitHub's signature for this repository's main branch", async () => {
  const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
  const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "k" };
  const fetcher = async () => Response.json({ keys: [jwk] });
  const b64 = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url");
  const good = { iss: "https://token.actions.githubusercontent.com", aud: "donna-vote-watcher", repository: "MaxW1050/Donna-s-busy", ref: "refs/heads/main", exp: 2000 };
  const token = async (claims) => {
    const body = b64({ alg: "RS256", kid: "k" }) + "." + b64(claims);
    const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(body));
    return body + "." + Buffer.from(sig).toString("base64url");
  };
  const ok = async (t) => allowed("Bearer " + t, fetcher, 1000e3);
  assert.equal(await ok(await token(good)), true);
  for (const bad of [{ repository: "x/y" }, { ref: "refs/heads/other" }, { aud: "x" }, { iss: "x" }, { exp: 999 }]) assert.equal(await ok(await token({ ...good, ...bad })), false, JSON.stringify(bad));
  const t = await token(good);
  assert.equal(await ok(t.slice(0, -4) + "AAAA"), false);
  assert.equal(await ok("junk"), false);
  assert.equal(await allowed(null, fetcher, 0), false);
});

const PAGES = { PAGES_TOKEN: "p", CF_ACCOUNT_ID: "a", PAGES_PROJECT: "donna-live" };
const pagesAnswer = (url) => Response.json({ success: true, result: String(url).endsWith("upload-token") ? { jwt: "j" } : {} });
/* What the deployments among `calls` serve: [{path: text}] */
function deployed(calls) {
  const texts = {};
  const out = [];
  for (const { url, init } of calls) {
    if (url.endsWith("/assets/upload")) for (const a of JSON.parse(init.body)) texts[a.key] = Buffer.from(a.value, "base64").toString();
    if (url.endsWith("/deployments")) out.push(Object.fromEntries(Object.entries(JSON.parse(init.body.get("manifest"))).map(([path, hash]) => [path, texts[hash]])));
  }
  return out;
}

test("both files are in one deployment", async () => {
  const calls = [];
  const fetcher = async (url, init) => { calls.push({ url: String(url), init }); return pagesAnswer(url); };
  const files = { "/live.json": '{"x":1}', "/live-app.json": '{"x":2}' };
  assert.equal(await publish(PAGES, files, fetcher), true);
  assert.deepEqual(calls.map((c) => c.url.split("/client/v4")[1]), ["/accounts/a/pages/projects/donna-live/upload-token", "/pages/assets/upload", "/accounts/a/pages/projects/donna-live/deployments"]);
  assert.deepEqual(deployed(calls), [files]);
  assert.match(await calls[2].init.body.get("_headers").text(), /Access-Control-Allow-Origin: \*/);
  assert.equal(await publish({}, files, fetcher), false, "not set up");
  await assert.rejects(publish(PAGES, files, async () => new Response("no", { status: 403 })));
});

test("two files that read the same are uploaded once and both served", async () => {
  const calls = [];
  const fetcher = async (url, init) => { calls.push({ url: String(url), init }); return pagesAnswer(url); };
  await publish(PAGES, { "/live.json": "{}", "/live-app.json": "{}" }, fetcher);
  assert.equal(JSON.parse(calls[1].init.body).length, 1);
  assert.deepEqual(deployed(calls), [{ "/live.json": "{}", "/live-app.json": "{}" }]);
});

test("the watcher publishes the app's file, without the news, beside the live file", async () => {
  const w = world({ answer: (url) => url.startsWith("https://api.cloudflare.com/") ? pagesAnswer(url) : undefined });
  const watcher = w.watcher(PAGES);
  await watcher.alarm();
  const [files] = deployed(w.calls);
  assert.equal(JSON.parse(files["/live.json"]).reports.length, 1);
  assert.deepEqual(JSON.parse(files["/live-app.json"]).reports, []);
  assert.deepEqual(JSON.parse(files["/live-app.json"]).votes, JSON.parse(files["/live.json"]).votes);
});

test("a watcher that last published before the app had a file publishes both at once, though nothing changed", async () => {
  const w = world({ answer: (url) => url.startsWith("https://api.cloudflare.com/") ? pagesAnswer(url) : undefined });
  await w.watcher(PAGES).alarm();
  const saved = w.saved.get("memory");
  delete saved.liveApp;  // as the earlier version saved it
  w.calls.length = 0;
  w.now += 120e3;
  await w.watcher(PAGES).alarm();
  assert.equal(deployed(w.calls).length, 1);
  assert.ok("/live-app.json" in deployed(w.calls)[0]);
  assert.equal(w.saved.get("memory").live.checkedAt, saved.live.checkedAt);
});

test("while the House is out, its record is read at most every 5 minutes, even with the Senate up", async () => {
  const w = world({ answer: (url) => url.includes("/floor/") ? new Response("", { status: 404 }) : null }), watcher = w.watcher();
  await watcher.alarm();
  const first = w.asked("/floor/");
  w.now += 60e3;
  await watcher.alarm();
  assert.equal(w.asked("/floor/"), first);
  w.now += 240e3;
  await watcher.alarm();
  assert.equal(w.asked("/floor/"), first * 2);
});

test("the bills come from the page's file alone", async () => {
  const w = world(), watcher = w.watcher();
  await watcher.alarm();
  assert.equal(w.asked("watchlist"), 0);
  assert.deepEqual(watcher.memory.bills.map((b) => b.id), ["hr11270"]);
});

test("one feed that cannot be read does not stop the others", async () => {
  const w = world(), watcher = w.watcher();
  const broken = new Response("x");
  broken.text = async () => ({ matchAll() { throw new RangeError("bad feed"); } });
  w.answer = (url) => url.endsWith("/TheHill") ? broken : null;
  await watcher.alarm();
  assert.deepEqual((await liveOf(watcher)).reports.map((r) => r.outlets), [["UPI"]]);
});

test("nicknames are kept when their file cannot be read", async () => {
  const w = world(), watcher = w.watcher();
  w.answer = (url) => url.endsWith("data/names.json") ? Response.json({ bills: { hr11270: { names: ["farm bill"] } } }) : null;
  await watcher.alarm();
  w.answer = (url) => url.endsWith("data/names.json") ? new Response("down", { status: 500 }) : null;
  w.now += 3600e3;
  await watcher.alarm();
  assert.deepEqual(watcher.memory.bills[0].names, ["farm bill"]);
});

test("the bills carry the nicknames in the repository's file", async () => {
  const w = world(), watcher = w.watcher();
  w.answer = (url) => url.endsWith("data/names.json") ? Response.json({ bills: { hr11270: { names: ["farm bill"] } } }) : null;
  await watcher.alarm();
  assert.deepEqual(watcher.memory.bills[0].names, ["farm bill"]);
});

test("out of session, a signing in the news is reported for a bill on the President's desk", async () => {
  const bill = { ...BILLS.bills[0], stage: "second", presented: true, updated: "2026-12-15" };
  const w = world({ answer: (url) => url.endsWith("data/bills.json") ? Response.json({ bills: [bill] })
    : url.includes("/floor/") ? new Response("", { status: 404 })
    : url.startsWith("https://feed.test/") ? new Response(rss("Trump signs Farm Act into law")) : undefined });
  const watcher = w.watcher();
  await watcher.alarm();
  assert.deepEqual((await liveOf(watcher)).reports.map((r) => [r.chamber, r.outcome]), [["President", "signed"]]);
  assert.equal(w.alarm, w.now + 900e3);
});
