/* The front door: anyone may read the live file, only this repository's GitHub jobs may send or ask
   for nicknames, and a timer every minute restarts the watcher if it ever stopped and starts the GitHub jobs that are due. */
import { allowed } from "./auth.js";
import { suggest } from "./names.js";
import { startDue } from "./timer.js";
export { Watcher } from "./watcher.js";

const watcher = (env) => env.WATCHER.get(env.WATCHER.idFromName("only"));  // one watcher, ever
const open = (res) => {
  const headers = new Headers(res.headers);
  headers.set("Access-Control-Allow-Origin", "*");
  headers.set("Cache-Control", "no-store");
  return new Response(res.body, { status: res.status, headers });
};

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (request.method === "GET" && pathname === "/live.json") return open(await watcher(env).fetch(request));
    if (request.method === "POST" && (pathname === "/ingest" || pathname === "/names")) {
      if (!(await allowed(request.headers.get("Authorization")))) return new Response("not allowed", { status: 401 });
      if (pathname === "/ingest") return watcher(env).fetch(request);
      return Response.json({ names: await suggest(env.AI, (await request.json()).bills || []) });
    }
    return new Response("not found", { status: 404 });
  },
  async scheduled(event, env) {
    await Promise.all([
      startDue(env, event.scheduledTime),
      watcher(env).fetch("https://watcher/ensure", { method: "POST" }),
    ]);
  },
};
