/* The page's data files come with the page, from GitHub, and app.js draws from them at once. Cloudflare has a copy
   that can be minutes newer: its stamps.json lists the dates, and only a newer file is downloaded. DATA_NEWER ends
   with those newer files, by the name of the global each one replaces. A spinner turns meanwhile, and a note says when
   Cloudflare could not be reached. A test can set another address first; empty: off. */
(function () {
  "use strict";
  const base = window.DATA_URL ?? (location.protocol === "file:" ? "" : "https://donna-data.pages.dev/data/");
  window.DATA_BASE = base;  // app.js reads its bigger files from here too
  const FILES = [["TRACKER", "bills", "generatedAt"], ["LIVE", "live", "checkedAt"], ["BUZZ", "buzz", "checkedAt"]];
  let lost = false;  // something asked for did not arrive: the page's own copy stands
  const get = (name) => fetch(base + name + ".json", { cache: "no-cache", signal: AbortSignal.timeout(8000) })
    .then((res) => res.ok ? res.json() : Promise.reject(new Error(res.status))).catch(() => { lost = true; return null; });
  const newer = (date, global, stamp) => date > ((window[global] || {})[stamp] || "");

  async function find() {
    const found = {}, stamps = (await get("stamps")) || {};
    /* Behind GitHub (uploads have stopped, say): app.js then takes its bigger files from GitHub, which have no date to compare */
    if (FILES.some(([global, name, stamp]) => (window[global] || {})[stamp] > stamps[name])) window.DATA_BASE = "";
    await Promise.all(FILES.map(async ([global, name, stamp]) => {
      if (!newer(stamps[name], global, stamp)) return;
      const copy = await get(name);
      if (!copy || (name === "bills" && !(copy.bills || []).length)) return;
      if (newer(copy[stamp], global, stamp)) found[global] = copy;
    }));
    return found;
  }

  const spinner = document.getElementById("checking");
  spinner.hidden = !base;
  window.DATA_NEWER = (base ? find() : Promise.resolve({})).finally(() => {
    spinner.hidden = true;
    if (lost) document.getElementById("unreached").textContent = " New data can\u2019t be reached.";
  });
})();
