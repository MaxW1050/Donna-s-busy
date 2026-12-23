/* GitHub's own timer starts jobs late (a 5-minute job ran about every 43), so Cloudflare's minute timer starts
   them on time. All times are UTC. The workflows keep their own GitHub timers in case this one stops. */
import { dispatch } from "./github.js";

/* 8 a.m. to midnight Eastern: from 13:00 UTC, running into the next UTC day until 05:00 */
function floorDue(hour, minute, weekday) {
  if (hour >= 5 && hour < 13) return false;
  const easternDay = hour < 5 ? (weekday + 6) % 7 : weekday;
  return minute % (easternDay === 0 || easternDay === 6 ? 15 : 5) === 0;
}

const JOBS = {
  "poll-live.yml": floorDue,
  "update-bills.yml": (hour, minute) => minute % 30 === 0,
  "update-cards.yml": (hour, minute) => minute === 7,
  "poll-buzz.yml": (hour, minute) => minute === 17,
  "update-index.yml": (hour, minute) => minute === 41 && hour % 4 === 0,
};

export function jobsDue(ms) {
  const d = new Date(ms), when = [d.getUTCHours(), d.getUTCMinutes(), d.getUTCDay()];
  return Object.keys(JOBS).filter((name) => JOBS[name](...when));
}

export async function startDue(env, ms, fetcher = fetch) {
  if (!env.GH_TOKEN) return;
  await Promise.all(jobsDue(ms).map((name) => dispatch(env, name, fetcher)));
}
