/* The Durable Object. Each alarm reads what is due, updates the live file, and sets the next alarm. */
import { parseHouse } from "./house.js";
import { parseFeed } from "./news.js";
import { empty, update, pace, liveFile } from "./state.js";
import { publish } from "./publish.js";

const DATA = "https://raw.githubusercontent.com/MaxW1050/Donna-s-busy/main/data/";
const JOB = "https://api.github.com/repos/MaxW1050/Donna-s-busy/actions/workflows/watcher-read.yml/dispatches";
const UA = "bill-tracker-vote-watcher";
const FAST = new Set(["The Hill", "Roll Call", "NBC News Politics", "CBS News Politics", "Fox News Politics", "The Guardian US Politics"]);
const HOUR = 3600e3;
const LABELS = { hr: "H.R.", s: "S.", hjres: "H.J.Res.", sjres: "S.J.Res.", hconres: "H.Con.Res.", sconres: "S.Con.Res.", hres: "H.Res.", sres: "S.Res." };
const congressOn = (ms) => Math.floor((new Date(ms - 3.5 * 86400e3).getUTCFullYear() - 1789) / 2) + 1;  // a new one sits from Jan 3
const stamp = (ms) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(ms).replace(/-/g, "");

export class Watcher {
  constructor(ctx, env, deps = {}) {
    this.ctx = ctx;
    this.env = env;
    this.fetcher = deps.fetch || ((...args) => fetch(...args));
    this.now = deps.now || Date.now;
    this.cache = new Map();  // url -> {etag, text}, so an unchanged floor file is not sent again
    this.publishing = Promise.resolve();
  }

  async load() {
    const saved = await this.ctx.storage.get("memory");
    this.memory ||= saved || { state: empty(), live: null, published: "", read: {}, refused: {}, bills: [], billsAt: 0, feeds: [], houseStamp: "", scannedAt: 0, jobAt: 0 };
    return this.memory;
  }

  async fetch(request) {
    const { pathname } = new URL(request.url);
    const m = await this.load();
    if (pathname === "/ensure") {
      if ((await this.ctx.storage.getAlarm()) === null) await this.ctx.storage.setAlarm(this.now());
      return new Response("ok");
    }
    if (pathname === "/ingest") {
      const sent = await request.json();
      const news = (sent.wires || []).map((i) => ({ ...i, published: Date.parse(i.published) || 0 }));
      await this.apply({ senate: sent.senate, news });
      return new Response("ok");
    }
    return Response.json(m.live || { bills: {}, checkedAt: "" });
  }

  /* One polite request. A refusal (403, 429, 503) rests that source, longer each time. null: nothing to read. */
  async get(url, name) {
    const m = this.memory, now = this.now(), rest = m.refused[name];
    if (rest && now < rest.until) return null;
    const known = this.cache.get(url);
    try {
      const res = await this.fetcher(url, { headers: { "User-Agent": UA, ...(known ? { "If-None-Match": known.etag } : {}) }, signal: AbortSignal.timeout(15e3) });
      if (res.status === 304 && known) return { text: known.text };
      if ([403, 429, 503].includes(res.status)) {
        const wait = Math.min(Math.max(15 * 60e3, (rest?.wait || 0) * 2), 6 * HOUR);
        m.refused[name] = { wait, until: now + wait };
        console.log(name + " refused with " + res.status);
        return null;
      }
      delete m.refused[name];
      if (!res.ok) return { missing: res.status === 404 };
      const text = await res.text(), etag = res.headers.get("etag");
      if (etag && url.includes("/floor/")) this.cache.set(url, { etag, text });
      return { text };
    } catch (e) {
      console.log(name + " failed: " + e.message);
      return null;
    }
  }

  /* The followed bills, with the watchlist's extra names; and the feed list. Read from the repository hourly. */
  async settings() {
    const m = this.memory, now = this.now();
    if (m.bills.length && now - m.billsAt < HOUR) return;
    const [bills, watch, feeds] = await Promise.all(["bills.json", "watchlist.json", "feeds.json"].map(async (f) => {
      const got = await this.get(DATA + f, f);
      try { return JSON.parse(got.text); } catch { return null; }
    }));
    if (bills?.bills) {
      const byId = new Map(bills.bills.map((b) => [b.id, b]));
      for (const e of watch?.bills || []) {
        const id = e.type + e.number;
        const b = byId.get(id) || { id, number: LABELS[e.type] + " " + e.number, origin: e.type.startsWith("h") ? "house" : "senate", stage: "introduced" };
        byId.set(id, { ...b, ...(e.title ? { title: e.title } : {}), ...(e.congress ? { congress: e.congress } : {}), aliases: e.aliases || [] });
      }
      m.bills = [...byId.values()].filter((b) => (b.congress || congressOn(now)) === congressOn(now))
        .map(({ id, number, origin, stage, title, aliases }) => ({ id, number, origin, stage, title, aliases }));
      m.billsAt = now;
    }
    if (feeds?.feeds) m.feeds = feeds.feeds;
  }

  /* The newest legislative day's file. Earlier days are only looked through every 5 minutes. */
  async readHouse() {
    const m = this.memory, now = this.now(), ids = m.bills.map((b) => [b.id, b.number]);
    const scan = !m.houseStamp || now - m.scannedAt >= 300e3;
    const days = scan ? Array.from({ length: 10 }, (_, i) => stamp(now - i * 86400e3)) : [m.houseStamp];
    for (const day of days) {
      const got = await this.get(`https://clerk.house.gov/floor/${day}.xml`, "House");
      if (!got) return null;  // refused or failed: keep what we had
      if (got.text?.includes("<floor_action")) {
        m.houseStamp = day;
        if (scan) m.scannedAt = now;
        return parseHouse(got.text, ids, now);
      }
      if (!got.missing) return null;
    }
    return null;
  }

  async readNews(every) {
    const m = this.memory, now = this.now();
    const due = m.feeds.filter((f) => !f.url.startsWith("https://news.google.com/"))  // AP and Reuters come from the GitHub job
      .filter((f) => now - (m.read[f.name] || 0) >= 1000 * (FAST.has(f.name) ? every : Math.max(every, 300)) - 5e3);
    const lists = await Promise.all(due.map(async (f) => {
      m.read[f.name] = now;
      const got = await this.get(f.url, f.name);
      return got?.text ? parseFeed(got.text).map((i) => ({ ...i, feed: f.name })) : [];
    }));
    return lists.flat();
  }

  async startJob(every) {
    const m = this.memory, now = this.now();
    if (!this.env.GH_TOKEN || now - m.jobAt < every * 1000 - 5e3) return;
    m.jobAt = now;
    try {
      const res = await this.fetcher(JOB, { method: "POST", body: JSON.stringify({ ref: "main" }), signal: AbortSignal.timeout(10e3),
        headers: { Authorization: "Bearer " + this.env.GH_TOKEN, Accept: "application/vnd.github+json", "User-Agent": UA } });
      if (!res.ok) console.log("GitHub job not started: " + res.status);
    } catch (e) {
      console.log("GitHub job not started: " + e.message);
    }
  }

  /* No awaits between reading and writing the memory, so a send that arrives mid-check is not lost */
  async apply(input) {
    const m = this.memory, now = this.now();
    m.state = update(m.state, input, m.bills, now);
    m.live = liveFile(m.state, m.bills, now, m.live);
    await this.ctx.storage.put("memory", m);
    await this.publishLatest();
  }

  /* One upload at a time, so an older file never lands after a newer one. A failed one is tried again next check. */
  publishLatest() {
    return (this.publishing = this.publishing.then(async () => {
      const m = this.memory, live = m.live;
      if (!live || m.published === live.checkedAt) return;
      try {
        if (await publish(this.env, JSON.stringify(live), this.fetcher)) {
          m.published = live.checkedAt;
          await this.ctx.storage.put("memory", m);
        }
      } catch (e) {
        console.log(e.message);
      }
    }));
  }

  async alarm() {
    const m = await this.load();
    await this.ctx.storage.setAlarm(this.now() + 300e3);  // if this check dies, another still comes
    let next = 300;
    try {
      await this.settings();
      const before = pace(m.state, this.now());
      const since = this.now() - (m.read.House || 0);
      let house;
      if (since >= (before.house || 0) * 1000 - 5e3) {
        m.read.House = this.now();
        house = (await this.readHouse()) || undefined;
      }
      if (house) m.state = update(m.state, { house }, m.bills, this.now());
      const { news, wires } = pace(m.state, this.now());
      const [items] = await Promise.all([news ? this.readNews(news) : [], this.startJob(wires)]);
      await this.apply({ news: items });
      next = pace(m.state, this.now()).tick;
    } finally {
      await this.ctx.storage.setAlarm(this.now() + next * 1000);
    }
  }
}
