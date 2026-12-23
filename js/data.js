/* The page's data files come with the page, from GitHub. Cloudflare has a copy that can be minutes newer: take
   whichever is newer, then start the page. A test can set another address first; empty: off. */
(async function () {
  "use strict";
  const base = window.DATA_URL ?? (location.protocol === "file:" ? "" : "https://donna-data.pages.dev/data/");
  window.DATA_BASE = base;  // app.js reads its bigger files from here too
  const FILES = [["TRACKER", "bills", "generatedAt"], ["LIVE", "live", "checkedAt"], ["BUZZ", "buzz", "checkedAt"]];
  if (base) await Promise.all(FILES.map(async ([global, name, stamp]) => {
    try {
      const res = await fetch(base + name + ".json", { cache: "no-cache", signal: AbortSignal.timeout(2500) });
      const copy = res.ok && await res.json();
      if (!copy || (name === "bills" && !(copy.bills || []).length)) return;
      if (copy[stamp] > ((window[global] || {})[stamp] || "")) window[global] = copy;
    } catch (e) {}  // the page's own copy stands
  }));
  const app = document.createElement("script");
  app.src = "js/app.js";
  document.body.appendChild(app);
})();
