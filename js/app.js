(function () {
  "use strict";

  /* Five equal steps. The line fills up to the station a bill has reached. */
  const STAGES = [
    { key: "introduced", name: "Introduced",     desc: "A member files the bill." },
    { key: "committee",  name: "Committee",      desc: "A committee votes to send it to the full chamber." },
    { key: "first",      name: "First chamber",  desc: "The chamber where it started passes it, House or Senate." },
    { key: "second",     name: "Second chamber", desc: "The other chamber passes it. If it changes the text, the first chamber has to agree." },
    { key: "law",        name: "President",      desc: "The President signs it, or it becomes law without a signature." }
  ];

  /* Which party holds the majority in each chamber, and the presidency, in each Congress. "R" or "D".
     A word takes the color of whoever controlled that chamber or office in the bill's own Congress.
     Add a line for each new Congress; one without a line gets no color. */
  const CONTROL = {
    119: { house: "R", senate: "R", president: "R" },
    120: { house: "D", senate: "D", president: "R" }
  };

  let TRACKER = window.TRACKER || { bills: [] };
  let BILLS = TRACKER.bills;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  /* Numbers start over each Congress. Bills of the first one tracked have bare ids ("hr1"); later ones say which
     Congress ("120-hr1"). A Congress ends at noon Eastern on January 3 of the year its successor begins. */
  const FIRST_CONGRESS = 119;
  const ordinal = (n) => n + (["th", "st", "nd", "rd"][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || "th");
  const congressOf = (b) => b.congress || FIRST_CONGRESS;
  const endYear = (congress) => 1789 + 2 * congress;
  const ended = (b) => Date.now() >= Date.UTC(endYear(congressOf(b)), 0, 3, 17);
  /* Work out progress and search text once, not on every keystroke */
  const squash = (s) => s.toLowerCase().replace(/[.\s]/g, "");  // "H.R. 2347" and "hr 2347" read alike
  /* Lowercase words with a space around each, so " tax " finds a whole word and " tax" the start of one.
     Apostrophes close up ("women's" is "womens"). */
  const spaced = (s) => " " + (s.toLowerCase().replace(/['\u2019]/g, "").match(/[\p{L}\p{N}]+/gu) || []).join(" ") + " ";
  const NICKNAMES = new Map();  // bill id -> "|farm bill|farm act|" (data/names.json)
  const AMENDS = /^(a bill )?to amend\b/i;
  const NAMED = /\bact\b,?( of| for fiscal years?)?( \d{4}([-\u2013]\d{4})?)?( i+)?\.?$/i;  // the title is a name: "... Act of 2025"
  const SKIPPED = new Set("a an and for in of on the to".split(" "));
  /* " ndaa " for "National Defense Authorization Act ...": the initials up to each "Act" in the title */
  function initials(words) {
    let letters = "", found = " ";
    for (const word of words.split(" ")) {
      if (!word || SKIPPED.has(word)) continue;
      letters += word[0];
      if (word === "act") found += letters + " ";
    }
    return found;
  }
  function prep(b) {
    b._step = STAGES.findIndex((s) => s.key === b.stage) + 1;
    b._pct = b._step / STAGES.length * 100;
    b._code = squash(b.number);
    b._n = b.number.replace(/^\D+/, "");
    b._title = b.title.toLowerCase();
    b._words = spaced(b.title);
    const more = [b.summary, b.longTitle].filter(Boolean).join(" ");  // what a match ranks lowest in
    b._hay = (b.number + " " + b._code + " " + b.title + " " + more).toLowerCase();
    /* every word of the hay, for matching in any order; the title's are already split */
    b._all = b._words + spaced(b.number + " " + b._code + " " + more).slice(1);
    b._kind = AMENDS.test(b.title) ? 0 : NAMED.test(b.title) ? 2 : 1;
    b._acr = b._kind ? initials(b._words) : "";
  }
  /* News buzz: headlines about each bill in the past 7 days (data/buzz.js, from scripts/poll_buzz.py) */
  let BUZZ = (window.BUZZ && window.BUZZ.counts) || {};
  let HEADLINES = (window.BUZZ && window.BUZZ.headlines) || {};  // a few linked ones for each
  const buzzOf = (b) => BUZZ[b.id] || 0;
  const BY_ID = new Map();
  const TRACKED = new Set();  // bills that have a card of their own
  /* A bill's companion is drawn like a bill, so its tooltips need to find it by id. A twin that is also
     tracked keeps its own, fuller record.
     PARTNER is the bill each bill is paired with: a bill's own twin, and the bill for a twin that has no card. */
  const PARTNER = new Map();
  function pair(b) {
    if (!b.twin) return;
    b.twin.congress = congressOf(b);  // a companion is always of the same Congress
    prep(b.twin);  // its line needs its progress even when it is tracked
    const held = BY_ID.get(b.twin.id);
    if (!held || held.short) BY_ID.set(b.twin.id, b.twin);  // a search result without a card has no tooltips
    PARTNER.set(b.id, b.twin);
    if (!PARTNER.has(b.twin.id)) PARTNER.set(b.twin.id, b);
  }
  /* A bill is superseded once its partner has been presented to the President or has become law. Both chambers have
     then passed identical text, so there is nothing left to vote on, and a veto would be fought on the vetoed bill, not
     its twin. Its line is drawn grey, ends at the first station it never reached (dashed), and shows nothing after it.
     Nothing in the data says a chamber has quietly given up on a bill, so that is never guessed. A bill that is itself
     on the President's desk is never grey. */
  const gone = (b) => {
    const p = PARTNER.get(b.id);
    return !!p && (p.stage === "law" || !!p.presented) && b.stage !== "law" && !b.presented && !b.rejected && !b.vetoed;
  };
  /* A simple resolution is finished once its own chamber agrees to it: there is nothing further for it to become. */
  const agreed = (b) => /^[HS]\.Res\./.test(b.number) && b.stage !== "introduced" && b.stage !== "committee";
  /* A concurrent resolution never goes to the President: once both chambers have passed it, it is finished. */
  const concurrent = (b) => /^[HS]\.Con\.Res\./.test(b.number);
  const adopted = (b) => concurrent(b) && !!b.cleared;
  /* Expired: its Congress ended with the bill still in Congress. One that is cleared for or on the President's desk
     can still be signed, and one voted down or vetoed already says how it ended. Grey, like a superseded bill. */
  const expired = (b) => ended(b) && b.stage !== "law" && !b.cleared && !b.presented && !b.rejected && !b.vetoed && !agreed(b) && !gone(b);
  const expiredText = (b) => "Expired when the " + ordinal(congressOf(b)) + " Congress ended";
  /* Active: still in play. Not signed, not voted down, not vetoed, and not grey. */
  const active = (b) => b.stage !== "law" && !b.rejected && !b.vetoed && !adopted(b) && !gone(b) && !expired(b);
  const supersededText = (b) => {  // tipView shortens it like any tooltip
    const p = PARTNER.get(b.id);
    return "Superseded.\n" + p.number + (p.stage === "law" ? " became law, " : p.pocketVetoed ? " was pocket vetoed, " : " was presented to the President, ") + fmt(p.updated);
  };

  /* Learn each member's party from every "Rep. Name (R-ST)" in the data, then color the name wherever it
     appears. Only the name is colored, never the "Rep." or "Sen." title. */
  const WHO = /\b(?:Rep|Sen|Del)\.\s+([A-Z][A-Za-z.'\u2019 -]*?)\s+\(([RD])-[A-Z]{2}\)/g;
  /* One pattern for every known name, longest first, so coloring a text is a single pass however many there are */
  let nameRe = null;
  const partyOf = new Map();  // name as it appears in escaped text -> "r" or "d"
  function learnNames(bills) {
    JSON.stringify(bills).replace(WHO, (m, name, party) => { partyOf.set(esc(name), party.toLowerCase()); return m; });
    const names = [...partyOf.keys()].sort((a, b) => b.length - a.length).map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    nameRe = names.length ? new RegExp("\\b(Rep\\.|Sen\\.|Del\\.) (" + names.join("|") + ")", "g") : null;
  }
  /* Everything worked out from the page's bills: at the start, and again when a newer copy of them arrives */
  function indexBills() {
    BY_ID.clear(); TRACKED.clear(); PARTNER.clear();
    BILLS.forEach((b) => { prep(b); BY_ID.set(b.id, b); TRACKED.add(b.id); });
    BILLS.forEach(pair);
    learnNames(BILLS);
  }
  indexBills();
  /* Escape text for HTML and color any known member name in it */
  const rich = (raw) => !nameRe ? esc(raw) : esc(raw).replace(nameRe, (m, title, name) => title + ' <span class="who p-' + partyOf.get(name) + '">' + name + "</span>");
  const $ = (id) => document.getElementById(id);
  /* Progress lines animate in as they scroll into view from below. Lines still below the screen wait "armed" (drawn
     empty); lines that left through the top are drawn finished. Keys of lines now on screen are kept so a re-render
     (search, filter) does not replay them. */
  const canAnimate = "IntersectionObserver" in window && !matchMedia("(prefers-reduced-motion: reduce)").matches;
  const onScreen = new Set();
  let scrollDir = 1, lastY = scrollY;  // which way the page last moved: a line that arrives while scrolling up is drawn finished
  addEventListener("scroll", () => { if (scrollY !== lastY) { scrollDir = scrollY > lastY ? 1 : -1; lastY = scrollY; } }, { passive: true });
  const lineObserver = canAnimate && new IntersectionObserver((entries) => {
    entries.forEach(({ target: m, isIntersecting, boundingClientRect: r }) => {
      const cl = m.classList;
      if (isIntersecting) { onScreen.add(m.dataset.key); if (cl.contains("arm")) { cl.remove("arm"); if (scrollDir > 0) cl.add("play"); } return; }
      onScreen.delete(m.dataset.key);
      const below = r.top + r.height / 2 > innerHeight / 2;  // the entry's own rect: no extra layout pass
      cl.remove("play");
      cl.toggle("arm", below);
    });
  }, { threshold: 0, rootMargin: "0px 0px -14px 0px" });  // 14px: the line sits that far down its box, so it starts the moment it shows
  const watchLines = (root) => { if (lineObserver) root.querySelectorAll(".meter[data-key]").forEach((m) => lineObserver.observe(m)); };

  const stepOf = (b) => STAGES.findIndex((s) => s.key === b.stage) + 1;
  const pctOf = (b) => b._pct;
  const fmt = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

  function stageLabel(key, origin, cleared) {
    const first = origin === "house" ? "House" : "Senate";
    const second = origin === "house" ? "Senate" : "House";
    return {
      introduced: "Introduced",
      committee: "Reported by committee",
      first: "Passed the " + first,
      second: cleared ? "Cleared for the President" : "Passed the " + second,
      law: "Became law"
    }[key];
  }

  /* Short label under each segment. House and Senate order depends on where the bill started. */
  function tickLabel(key, origin) {
    if (key === "first") return origin === "house" ? "House" : "Senate";
    if (key === "second") return origin === "house" ? "Senate" : "House";
    return STAGES.find((s) => s.key === key).name;
  }

  function tipText(b, i) {
    if (i === stepOf(b) && gone(b)) return supersededText(b);  // the dashed stop says why the line ends
    if (i === stepOf(b) && expired(b)) return expiredText(b);
    const own = b.tips && b.tips[STAGES[i].key];
    if (own) return own;
    if (i >= stepOf(b)) return "";  // nothing to say about a step not reached
    /* A chamber that has voted but is not in the bill's history yet (Congress.gov lags the floor) takes its note from the floor feed */
    const live = window.LIVE && window.LIVE.bills && window.LIVE.bills[b.id];
    const chamber = i === 2 ? b.origin : i === 3 ? (b.origin === "house" ? "senate" : "house") : null;
    return live && live.note && chamber && String(live.chamber).toLowerCase() === chamber ? live.note : "Completed";
  }

  /* Shorten a recorded action for display: "House passed the bill with an amendment, 376-43, Dec 11, 2026."
     becomes "House passed 376-43, Dec 11". One line per sentence. The current year is dropped from dates. */
  const glue = (s) => s.replace(/\b([A-Z][a-z]{2}) (\d{1,2})\b/g, "$1\u00a0$2");  // keep "Dec 11" from splitting across lines
  const THIS_YEAR_END = new RegExp(", " + new Date().getFullYear() + "$");
  const THIS_YEAR_BEFORE_DOT = new RegExp(", " + new Date().getFullYear() + "(?=\\.)");
  function concise(text) {
    return glue(text.replace(/signed the bill\. It became /, "signed ")
      .split(/(?<=\.)\s+(?=[A-Z])/)
      .map((s) => s.replace(/\.$/, "")
        .replace(/^Committee voted to report the bill/, "Committee reported")
        .replace(/ the bill/, "")
        .replace(/ with(?:out)? (?:an? )?amendment/, "")
        .replace(/ the (Senate|House) amendment/, " $1 amendment")
        .replace(/, (\d+-\d+)/, " $1")  // no comma before a vote tally: the only comma left is before the date
        .replace(THIS_YEAR_END, ""))
      .join("\n"));
  }

  /* What the tooltip says. Introduced reads "By Sen. Name (P-ST), date." and a skipped committee reads
     "No committee vote." Everything else is shortened, one line per sentence. */
  function tipView(b, i) {
    let t = tipText(b, i);
    if (STAGES[i].key === "introduced") {
      t = t.replace(/^Introduced in the (?:House|Senate) by /, "By ");
      if (/^(Rep|Sen|Del)\./.test(t)) t = "By " + t;
      return { text: t.replace(THIS_YEAR_BEFORE_DOT, ""), plain: true };
    }
    if (/^Skipped\.\s*/.test(t)) return { text: t.replace(/^Skipped\.\s*/, ""), plain: true };
    return { text: concise(t), plain: false };
  }

  /* The popup over the station a bill is waiting on: one short line. In order of priority:
       1. Polling saw recent floor action on the bill, e.g. "Senate cloture agreed 92-7, Dec 17".
       2. The bill has a "voteAt" time: "Vote scheduled Dec 18, 2 PM ET".
       3. The chamber that votes next has a session coming up: "Next session Dec 21, 9 AM ET".
     Between 1 and 2, a chamber that convened in the last 12 hours reads "In session" (in orange).
     Otherwise there is no popup. Times are Eastern. */
  /* Formatters are built once: creating an Intl formatter is far slower than using one. */
  const ET_DAY = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric" });
  const ET_HOUR = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric" });
  const ET_HOUR_MIN = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" });
  const ET_MIN = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", minute: "numeric" });
  function etText(iso) {
    const d = new Date(iso);
    const time = (ET_MIN.format(d) === "0" ? ET_HOUR : ET_HOUR_MIN).format(d);
    return (ET_DAY.format(d) + ", " + time + " ET").replace(/ /g, "\u00a0");  // no-break spaces keep it on one line
  }
  function convene(b, i) {
    const L = window.LIVE || {};
    const chamber = i === 2 ? b.origin : i === 3 ? (b.origin === "house" ? "senate" : "house") : null;  // stations 3 and 4 are chamber votes
    return chamber === "house" ? L.houseNext : chamber === "senate" ? L.senateNext : null;
  }
  const IN_SESSION = "In session";
  const SESSION_MS = 12 * 3600e3;  // a chamber that convened within this long ago, with no later session listed, is still in session
  /* Both chambers agree on the text but the bill has not been sent to the President yet. It is being "enrolled":
     the originating chamber prepares the final copy and its leaders sign it. */
  const preparing = (b) => b.cleared && !b.presented && !concurrent(b);
  /* On the desk: when it was presented and the last day to sign or veto it (not counting Sundays, worked out by
     scripts/update_bills.py). After that day the record decides the outcome, so none is named here, unless the news
     reports a signing or veto the record does not show yet. */
  const monthDay = (iso) => ET_DAY.format(new Date(iso + "T12:00:00Z"));  // "Dec 30": noon UTC is the same day in Eastern time
  function deskText(b) {
    const said = reportsFor(b).find((r) => r.chamber === "President");
    const under = (line) => concise(b.tips.law) + "\n" + glue(line);
    if (said) return under(said.outcome.charAt(0).toUpperCase() + said.outcome.slice(1) + ", per news reports");
    if (!b.signBy) return concise(b.tips.law);
    return easternDay(Date.now()) > b.signBy ? glue("Window ended " + monthDay(b.signBy) + ". Awaiting the record")
      : under("Sign by " + monthDay(b.signBy));
  }
  function popText(b, i) {
    if (preparing(b)) return "Being prepared for the President";
    if (b.presented && b.tips && b.tips.law && b.stage !== "law") return deskText(b);  // the bill is on the President's desk: say so, not what the floor did before
    const live = window.LIVE && window.LIVE.bills && window.LIVE.bills[b.id];
    if (live && live.note) return glue(live.note.charAt(0).toUpperCase() + live.note.slice(1));
    const iso = convene(b, i);
    const age = iso ? Date.now() - new Date(iso) : NaN;  // negative: the session is still to come
    if (age >= 0 && age < SESSION_MS) return IN_SESSION;
    if (b.voteAt && !isNaN(new Date(b.voteAt))) return "Vote scheduled " + etText(b.voteAt);
    return age < 0 ? "Next session " + etText(iso) : "";
  }

  /* "House", "Senate" or "President" in bold, in the color of the party that held it in the bill's Congress */
  const partyWord = (b, word) => {
    const held = CONTROL[congressOf(b)];
    return "<b" + (held ? ' class="p-' + held[word.toLowerCase()].toLowerCase() + '"' : "") + ">" + word + "</b>";
  };
  /* A popup that opens with "House" or "Senate" colors that word by the party in control of the chamber */
  function popHtml(b, text) {
    if (text === IN_SESSION) return '<b class="live">' + text + "</b>";  // orange
    const u = text.match(/^([\s\S]*\n)(.*per news reports)$/);  // the news's line is orange, like its History note
    if (u) return esc(u[1]) + '<span class="live">' + esc(u[2]) + "</span>";
    const m = text.match(/^(House|Senate)\b([\s\S]*)$/);
    return m ? partyWord(b, m[1]) + esc(m[2]) : esc(text);
  }

  /* A box that wraps gets the full max-width even when its lines are short. Narrow it as far as it can go
     without adding a line, and never below its longest unbreakable chunk (a date, say), padding included. */
  function fit(el) {
    el.style.width = "";
    const height = el.offsetHeight;
    let hi = el.offsetWidth + 1;  // offsetWidth is rounded: a box cut to 165px when it needs 165.4 would wrap
    el.style.width = "min-content";
    let lo = Math.min(el.offsetWidth, hi) - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      el.style.width = mid + "px";
      if (el.offsetHeight > height) lo = mid; else hi = mid;
    }
    el.style.width = hi + "px";
  }
  /* A popup is centred over its station, so near the edge of a narrow screen it can stick out of the card. Slide it
     back inside, keeping it as close to its station as it can be. All positions are read before any popup moves,
     so the page is laid out once, not once per popup. */
  function keepInside(pops) {
    pops.forEach((pop) => { pop.style.marginLeft = ""; });
    const shifts = pops.map((pop) => {
      const r = pop.getBoundingClientRect(), box = pop.closest(".card").getBoundingClientRect();
      return r.right > box.right ? box.right - r.right : r.left < box.left ? box.left - r.left : 0;
    });
    pops.forEach((pop, i) => { if (shifts[i]) pop.style.marginLeft = shifts[i] + "px"; });
  }
  /* Every keystroke in the search box redraws the list, and fitting a popup takes several layouts. Its width depends
     only on its text and the font (and on a very narrow window), so each text is fitted once and the width reused.
     Forgotten when the font loads or the window is resized. */
  const popWidths = new Map();
  function fitPops() {
    const pops = [...document.querySelectorAll(".pop")];
    pops.forEach((pop) => {
      const known = popWidths.get(pop.innerHTML);
      if (known) pop.style.width = known;
      else { fit(pop); popWidths.set(pop.innerHTML, pop.style.width); }
    });
    keepInside(pops);
  }

  /* A link that leaves the site */
  const ext = (url, text, attrs = "") => '<a href="' + esc(url) + '" target="_blank" rel="noopener"' + attrs + ">" + text + "</a>";
  const srcLink = (e) => e.source ? " " + ext(e.source.url, esc(e.source.label)) : "";

  /* The progress line for one bill: stations, labels and hover areas. A bill's twin is drawn with the same function. */
  /* Where a bill's line runs to, how it ended and how long it takes to draw: the line and the History arrow share these */
  function route(b) {
    const N = STAGES.length, step = stepOf(b), isExpired = expired(b), isGone = isExpired || gone(b);  // isGone: grey
    const stopped = b.vetoed || b.rejected;  // vetoed, or voted down for good in a chamber
    /* How it ended: green once it is law (a veto override included), red only when nothing can change any more
       (voted down, or a veto that stands). A bill held up but still able to move is orange, the whole line and its ring: a veto
       Congress can still override, or a latest floor vote that lost. */
    const dead = b.rejected || b.vetoFinal || (b.vetoed && ended(b));
    /* One station per step, centred over its label. The line fills up to the last station reached; the next one,
       where the bill is waiting to be passed, has a purple ring, a hollow center, and radiates. */
    const waiting = step < N && !stopped && !isGone && !adopted(b) && !(ended(b) && agreed(b));  // a bill that is waiting on its next station
    /* Its latest floor vote lost (scripts/update_bills.py): the station it is waiting on is ringed in orange and says so */
    const stalled = waiting && !b.cleared && !b.presented && b.stalled || "";
    const result = dead ? "bad" : b.stage === "law" ? "ok" : b.vetoed || stalled ? "veto" : "";  // a vetoed bill is never at "law"
    /* The line runs to the waiting station, or to the ring where a vetoed or rejected bill was stopped,
       or to the last station reached. */
    const reach = isGone ? step - 1 : preparing(b) && waiting ? step - 1 : waiting || stopped ? step : step - 1;  // no line out to the President while the bill is still being prepared
    const dur = Math.max(0.2, 0.125 * reach);  // the whole line, Introduced to President, takes half a second
    return { isGone, isExpired, stopped, dead, result, waiting, stalled, reach, dur };
  }
  function meter(b, isTwin) {
    const pct = pctOf(b);
    const N = STAGES.length;
    const step = stepOf(b);
    const { isGone, isExpired, stopped, dead, result, waiting, stalled, reach, dur } = route(b);
    /* A partner's line joins its bill's President station with a rising line, but only while both bills are active.
       Otherwise nothing joins, and the partner's line keeps its own President station. */
    const partner = isTwin && PARTNER.get(b.id);
    const joined = isTwin && active(b) && !!partner && active(partner);
    const shown = STAGES.slice(0, (isGone ? step : N - 1) + 1);  // the stations drawn: a superseded line ends at its dashed stop
    /* The popup over the station a bill waits on shows on the bill's own line and on its partner's line, but not on a
       superseded line, and not over the President station of a joined partner line, where the joining line rises.
       An expired line always has one, over its dashed stop, to say why it ends there. */
    const withPop = !isGone && (!joined || step < N - 1);
    const stageName = (b.vetoed ? (b.pocketVetoed ? "Pocket vetoed" : "Vetoed") + " by the President" : b.rejected ? "Rejected" : stageLabel(b.stage, b.origin, b.cleared && !concurrent(b))) + (isExpired ? ", expired" : isGone ? ", superseded" : "") + (stalled && ". " + stalled);
    const segs = STAGES.slice(0, Math.ceil(reach)).map(() => '<i class="seg"></i>').join("");
    /* Timing of the scroll-in: the line takes longer the further it goes (same speed for every bill), and a station lights up when the line reaches it */
    const key = (isTwin ? "t:" : "") + b.id;
    const arm = canAnimate && !onScreen.has(key);
    const at = (i) => "--at:" + (i / Math.max(reach, 1)).toFixed(3);
    const nodes = shown.map((s, i) => '<i class="node' + (i < step ? " done" : "") + (i === step && isGone ? " gone-stop" : "") + (i === step && waiting ? " wait" + (stalled ? " stalled" : "") : "") + (i === step && stopped ? " stop" + (dead ? " dead" : "") : "") + (i === N - 1 && result === "ok" ? " fin" : "") + '" style="left:' + ((i + 0.5) / N * 100) + '%;' + at(i) + '"></i>').join("");
    const spark = reach > 0 ? '<i class="spark" style="--end:' + (10 + reach / N * 100).toFixed(2) + '%"></i>' : "";
    const text = isExpired ? expiredText(b) : withPop && waiting && (stalled.replace(" (", "\n(") || popText(b, step));
    const pop = text ? '<span class="pop' + (text.includes("\n") ? " two" : "") + '" style="left:' + ((step + 0.5) / N * 100) + '%">' + popHtml(b, text) + "</span>" : "";
    const scale = shown.map((s, i) => '<span class="' + (i < step ? "done" : "") + (i === step - 1 ? " cur" : "") + '" style="' + at(i) + '">' + esc(tickLabel(s.key, b.origin)) + "</span>").join("");
    const hits = '<div class="hits">' + shown.map((s, i) =>
      '<span class="hit' + (i < step || tipText(b, i) ? "" : " none") + '" role="img" tabindex="0" data-bill="' + esc(b.id) + '" data-i="' + i + '" aria-label="' +
      esc(tickLabel(s.key, b.origin) + (tipText(b, i) ? ": " + tipView(b, i).text.replace(/\n/g, " ") : "")) + '"></span>').join("") + "</div>";
    return '<div class="meter' + (arm ? " arm" : "") + (result ? " " + result : "") + (isGone ? " gone" : "") + (joined ? " joined" : "") + '" data-key="' + esc(key) + '" style="--dur:' + dur.toFixed(2) + 's">' +
      '<div class="track"' + (isGone ? ' style="--stop:' + ((step + 0.5) / N * 100).toFixed(2) + '%"' : "") + ' role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(pct) + '" aria-valuetext="' + esc(stageName) + '" aria-label="' + esc(b.number) + ' progress">' +
        '<div class="fill" style="width:' + (reach / N * 100) + '%">' + segs + "</div>" + spark + nodes + pop + "</div>" +
      '<div class="scale" aria-hidden="true">' + scale + "</div>" + hits + "</div>";
  }

  /* A bill's companion: one row under the bill's line with the toggle and the companion's name, written the way the
     bill's own header is (number in bold, smaller). The toggle opens the companion's line
     under that row. The bill's own line stays as it is. The companion's line runs right to the same column as the
     President station, then a perpendicular line rises to that station, broken where the label "President" sits
     (see layoutTwin). */
  function twinBlock(b, key) {
    const t = b.twin;
    if (!t) return "";
    const id = "tw-" + key;
    const r = route(BY_ID.get(t.id) || t);  // a card of its own may be newer than the copy here
    const tone = r.isGone ? "gone" : r.result;  // the companion line's color, worn by the toggle's arrow
    return '<div class="twinhead' + (tone && " " + tone) + '">' +
        '<button type="button" class="twintoggle" aria-expanded="false" aria-controls="' + esc(id) + '">View companion</button>' +
        /* named like the bill's own header (number in bold). The number links to the companion's own card when it has one. */
        '<div class="top twintop">' + (TRACKED.has(t.id) ? '<a class="num twinlink" href="#' + esc(t.id) + '">' + esc(t.number) + "</a>" : '<span class="num">' + esc(t.number) + "</span>") + "</div>" +
      "</div>" +
      '<div class="twin" id="' + esc(id) + '" hidden><div class="merge"></div></div>';  // its line is added the first time it opens
  }

  /* The companion row lines up with the "Introduced" label of the bill's own line above it, which is centred under
     the first station, so how far in it sits depends on the font and the width. Measured, like layoutTwin. */
  function alignTwinHeads() {
    const rows = [...document.querySelectorAll(".twinhead")];
    rows.forEach((row) => row.style.setProperty("--align", "0px"));  // measure from the card's edge
    const inset = rows.map((row) => {
      const text = document.createRange();
      text.selectNodeContents(row.closest(".card").querySelector(".main > .meter .scale span:first-child"));
      return text.getBoundingClientRect().left - row.getBoundingClientRect().left;
    });
    rows.forEach((row, i) => row.style.setProperty("--align", Math.max(0, inset[i]) + "px"));
  }

  /* Draw the perpendicular line from the companion's line up to the bill's President station, leaving a gap around
     the bill's own "President" label. Needs the companion on screen, so it runs when the companion opens and again
     when the window or fonts change the layout. Positions are measured, not assumed. */
  function layoutTwin(box) {
    const card = box.closest(".card"), t = BY_ID.get(card.dataset.id).twin;
    const mid = (el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; };
    const mainTrack = card.querySelector(".main > .meter .track");
    const w = mainTrack.getBoundingClientRect().width, top = mid(mainTrack), h = mid(box.querySelector(".track")) - top;
    const text = document.createRange();
    text.selectNodeContents(card.querySelector(".main > .meter .scale span:last-child"));
    const label = text.getBoundingClientRect();
    const x = w * (STAGES.length - 0.5) / STAGES.length, gap = 6, station = 9;  // the President station's column, the space left around the label, and the station's edge
    const above = label.top - top - gap, below = label.bottom - top + gap;
    /* Colored once the companion has reached the President: signed, or waiting there and no longer being prepared */
    const reached = t.stage === "law" || (t.stage === "second" && !preparing(t) && !t.vetoed && !t.rejected && !expired(t));
    const merge = box.querySelector(".merge");
    if (!box.querySelector(".meter.joined")) { merge.innerHTML = ""; return; }  // nothing joins when either line is grey (see meter())
    merge.style.top = (top - box.getBoundingClientRect().top) + "px";
    merge.style.height = h + "px";
    merge.innerHTML = '<svg class="mergesvg" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" aria-hidden="true">' +
      '<path class="' + (reached ? "on" : "") + '" d="' + (above > station ? "M" + x + " " + station + " V" + above + " " : "") + "M" + x + " " + below + " V" + h + '"/></svg>';
  }

  /* What the news reports and the official record does not show yet: its own line in the history, in orange */
  const nameList = (names) => names.length < 3 ? names.join(" and ") : names[0] + ", " + names[1] + " and more";  // two outlets named at most
  const reportsFor = (b) => ((window.LIVE && window.LIVE.reports) || [])
    .filter((r) => r.bill === b.id && (r.chamber === "President"
      ? b.presented && !b.signed && b.stage !== "law" && !b.vetoed  // a signing or veto: until the record shows either
      : waitingFor(b, r.chamber)));
  function unofficial(b) {
    return reportsFor(b)
      .map((r) => '<li class="unofficial"><time datetime="' + esc(r.at) + '">' + fmt(easternDay(r.at)) + "</time><span>" +
        esc(nameList(r.outlets) + (r.outlets.length > 1 ? " report the " : " reports the ") + r.chamber + " " + r.outcome + " this bill" + (r.how ? " " + r.how : "") + ". Not yet official.") + "</span></li>")
      .join("");
  }
  const ET_ISO = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" });  // made once: a render asks many times
  const easternDay = (iso) => ET_ISO.format(new Date(iso));  // "2026-12-30"

  /* The card's description. Where Congress.gov has written none yet (only the sponsor line is there), the bill's
     official long title stands above the sponsor. A longer one than two lines gets a More button (see fitSums). */
  const bare = (text) => text.toLowerCase().replace(/[^a-z0-9]/g, "");
  function description(b, key) {
    const sum = b.summary || "";
    if (!sum || sum.startsWith("Sponsored by ")) {
      const long = b.longTitle && bare(b.longTitle) !== bare(b.title) ? b.longTitle : "";
      return (long ? '<p class="longtitle" title="' + esc(long) + '">' + esc(long) + "</p>" : "") +
        (sum ? '<p class="sum">' + rich(sum) + "</p>" : "");
    }
    const id = esc("s-" + key);
    return '<p class="sum" id="' + id + '">' + rich(sum) + ext(b.congressUrl, "Congress.gov", ' class="sumlink" hidden') + "</p>" +
      '<button type="button" class="fulltoggle" aria-expanded="false" aria-controls="' + id + '" hidden>More</button>';
  }
  /* Only a description cut off at two lines has more to show. All are measured before any button appears. */
  function fitSums() {
    const toggles = [...document.querySelectorAll('.fulltoggle[aria-expanded="false"]')];
    const cut = toggles.map((t) => { const p = t.previousElementSibling; return p.scrollHeight > p.clientHeight + 1; });
    toggles.forEach((t, i) => { t.hidden = !cut[i]; });
  }

  /* "In the news": the newest headlines about a bill that counts under Media buzz */
  function news(b) {
    const items = (buzzOf(b) && HEADLINES[b.id] || []).filter((h) => /^https?:\/\//.test(h.url)).slice(0, 3);
    if (!items.length) return "";
    return '<div class="news"><h3>In the news</h3><ul>' + items.map((h) =>
      '<li><span class="outlet">' + esc(h.source) + ", " + fmt(h.date) + "</span>" + ext(h.url, esc(h.title)) + "</li>").join("") + "</ul></div>";
  }

  /* `key` names the card's elements: the bill's id, with a suffix on its second card (two "Recently moved" groups) */
  function card(b, key = b.id) {
    /* The newest event is already shown as the latest update (with its link), so History leaves it out */
    const latest = b.status ? b.events.filter((e) => e.text === b.status && e.date === b.updated).pop() : null;
    const hist = unofficial(b) + b.events.filter((e) => e !== latest).reverse().map((e) =>
      '<li><time datetime="' + esc(e.date) + '">' + fmt(e.date) + "</time>" + rich(e.text) +
      srcLink(e) + "</li>"
    ).join("");

    return '<li class="card" id="' + esc(key) + '" data-id="' + esc(b.id) + '">' +
      '<div class="top"><span class="num">' + esc(b.number) + '</span><a class="origin" href="' + esc(b.congressUrl) + '" target="_blank" rel="noopener" aria-label="' + esc(b.number) + ' on Congress.gov">' + (b.origin === "house" ? "House bill" : "Senate bill") + "</a>" +
      (manyCongresses ? '<span class="congress">' + ordinal(congressOf(b)) + " Congress</span>" : "") + "</div>" +
      '<div class="main"><h2 title="' + esc(b.title) + '">' + esc(b.title) + "</h2>" +
      description(b, key) +
      (b.short && cardsLoading && b.stage !== "introduced" ? '<p class="sum"><span class="spinner" aria-hidden="true"></span>Loading additional information</p>' : "") +
      meter(b, false) + twinBlock(b, key) +
      (hist ? '<button type="button" class="histtoggle" style="--dur:' + route(b).dur.toFixed(2) + 's" aria-expanded="false" aria-controls="h-' + esc(key) + '">History</button>' : "") +
      '<div class="now"><p class="nowhead"><time datetime="' + esc(b.updated) + '">' + fmt(b.updated) + "</time></p>" +
        (b.status ? '<p class="act">' + rich(b.status) + (latest ? srcLink(latest) : "") + "</p>" : "") + "</div>" +
      (hist ? '<div class="histwrap" id="h-' + esc(key) + '" hidden><ol class="hist">' + hist + "</ol></div>" : "") +
      news(b) + "</div></li>";
  }

  /* Every other bill in the Congress, for search. The list is on its own branch (scripts/update_index.py) and is
     fetched after the page is drawn. Once a new Congress has started, the last one's list and cards stay on branches
     that carry its number ("bill-index-119"), and search reads both. */
  const branchUrl = (branch, name) => "https://raw.githubusercontent.com/MaxW1050/Donna-s-busy/" + branch + "/" + name;
  const SHOWN_MAX = 20;  // search results drawn at once: drawing is what makes typing lag on a slow phone
  const TYPING_MS = 120;  // search once the typing pauses, not on every letter
  const KINDS = {  // type -> [number prefix, Congress.gov address part, origin chamber]
    hr: ["H.R.", "house-bill", "house"], s: ["S.", "senate-bill", "senate"],
    hjres: ["H.J.Res.", "house-joint-resolution", "house"], sjres: ["S.J.Res.", "senate-joint-resolution", "senate"],
    hconres: ["H.Con.Res.", "house-concurrent-resolution", "house"], sconres: ["S.Con.Res.", "senate-concurrent-resolution", "senate"],
    hres: ["H.Res.", "house-resolution", "house"], sres: ["S.Res.", "senate-resolution", "senate"]
  };
  /* Every bill a search looks through, newest first. Sorted when the list arrives, so a search never sorts. */
  const byNewest = (a, b) => a.updated < b.updated ? 1 : a.updated > b.updated ? -1 : 0;  // ISO dates
  const newestFirst = (bills) => bills.slice().sort(byNewest);
  let listState = "loading", pool = newestFirst(BILLS), drawn = "";
  let cards = [], listAsked = false, cardsAsked = false, cardsLoading = false, carded = 0, lists = null, olderMissing = 0;
  /* Cards name their Congress once bills of more than one are around */
  let manyCongresses = false;
  function countCongresses() {
    const shown = [...new Set([...BILLS.map(congressOf), ...(TRACKER.congresses || []), ...(lists || []).map((l) => l.congress)])].sort((a, b) => a - b);
    manyCongresses = shown.length > 1;
    if (shown.length) nameCongresses(shown);
  }
  /* The footer names the Congresses whose bills are shown, and says whether each has ended */
  function nameCongresses(shown) {
    $("congress-ends").textContent = shown.map((c) => ended({ congress: c })
      ? "The " + ordinal(c) + " Congress ended on January 3, " + endYear(c) + ". Its bills still in Congress then expired."
      : "The " + ordinal(c) + " Congress ends on January 3, " + endYear(c) + ". Bills still in Congress then expire.").join(" ");
  }
  countCongresses();
  function prepList(data) {
    lists = data;
    countCongresses();
    const others = [];
    for (const list of lists) {
      const at = Object.fromEntries(list.fields.map((f, i) => [f, i]));
      const prefixId = list.congress === FIRST_CONGRESS ? "" : list.congress + "-";
      for (const r of list.bills) {
        const id = prefixId + r[at.type] + r[at.number];
        if (TRACKED.has(id) || !KINDS[r[at.type]]) continue;
        const [prefix, slug, origin] = KINDS[r[at.type]], action = r[at.action];
        /* a law or a veto can sit behind a later action, so the list says so itself (scripts/update_index.py) */
        const presented = r[at.stage] !== "law" && /^(Presented to|Signed by) President/.test(action), pocket = r[at.veto] === "pocket" || /^Pocket Vetoed/i.test(action);
        /* shaped like the page's own bills, so it is drawn the same way; it has no summary or history */
        const o = { id, congress: list.congress, number: prefix + " " + r[at.number], title: r[at.title], origin, stage: r[at.stage],
          updated: r[at.actionDate], status: action, vetoed: pocket || r[at.veto] === "veto" || /^Vetoed by President/.test(action), overridden: r[at.veto] === "override", pocketVetoed: pocket, vetoFinal: pocket, presented, signed: /^Signed by President/.test(action),
          cleared: presented || /^Cleared for White House/.test(action), summary: "", events: [], tips: {}, short: true,
          congressUrl: "https://www.congress.gov/bill/" + ordinal(list.congress) + "-congress/" + slug + "/" + r[at.number] };
        prep(o);
        if (!BY_ID.has(o.id)) BY_ID.set(o.id, o);  // its tooltips find it by id
        others.push(o);
      }
    }
    pool = newestFirst(BILLS.concat(others));
    listState = "ready";
    useCards();
  }
  /* Swap a short card for the full one once both downloads are in. A card built before the bill's latest action is
     left out, so a search never shows an older status than the list has. */
  function useCards() {
    if (!cards.length || listState !== "ready") return;
    const full = new Map(cards.flatMap((set) => set.bills).map((c) => [c.id, c])), used = [];
    pool = pool.map((b) => {
      const c = full.get(b.id), line = c && c.listed && c.listed[1];
      if (!line || TRACKED.has(b.id) || line[0] !== b.updated || line[1] !== b.status) return b;
      prep(c);
      BY_ID.set(c.id, c);
      pair(c);
      used.push(c);
      return c;
    });
    learnNames(used);  // once, when the cards arrive
    carded = used.length;
  }
  /* The names people use for bills: nicknames the data job collects (data/names.json), and a short hand-kept list
     of common names for what titles call something else (data/common_names.json) */
  let COMMON = {}, namesAsked = false, namesLoading = false;
  function loadNames() {
    namesAsked = namesLoading = true;
    const get = (name) => download(name, branchUrl("main", "data/" + name)).catch(() => null);  // search works without
    Promise.all([get("names.json"), get("common_names.json")]).then(([nicknames, common]) => {
      for (const [id, entry] of Object.entries((nicknames && nicknames.bills) || {}))
        if (entry.names.length) NICKNAMES.set(id, "|" + entry.names.map((n) => spaced(n).trim()).join("|") + "|");
      COMMON = common || {};
      namesLoading = false;
      if ($("q").value.trim()) repaint();
    });
  }
  /* One of the big files: Cloudflare's copy (js/data.js), or GitHub's when that does not answer */
  function download(name, github) {
    const get = (url) => fetch(url).then((r) => r.ok ? r.json() : Promise.reject(new Error(r.status)));
    /* after data.js has seen whether Cloudflare is up to date */
    return (window.DATA_NEWER || Promise.resolve()).then(() => window.DATA_BASE ? get(window.DATA_BASE + name).catch(() => get(github)) : get(github));
  }
  /* A file of the sitting Congress and, once there is one, the same file of the last: [that one, the last's or null] */
  async function downloadBoth(name, branch) {
    const now = await download(name, branchUrl(branch, name)), last = now.congress - 1;
    if (!(last >= FIRST_CONGRESS)) return [now];
    return [now, await download(name.replace(".json", "-" + last + ".json"), branchUrl(branch + "-" + last, name)).catch(() => null)];
  }
  /* Redraw a search because a download arrived: what was opened stays open */
  function redraw() {
    if ($("q").value.trim() || show || $("sort").value === "updated") repaint(false);
  }
  /* Draw the list again, keeping what was opened. `changed`: the bills themselves changed, so the same view is redrawn. */
  function repaint(changed = true) {
    if (changed) drawn = "";
    const open = [...$("list").querySelectorAll('[aria-expanded="true"]')].map((b) => b.getAttribute("aria-controls"));
    render();
    open.forEach((id) => { const b = $("list").querySelector('[aria-controls="' + id + '"][aria-expanded="false"]'); if (b) b.click(); });
  }
  function loadCards() {
    cardsAsked = cardsLoading = true;
    downloadBoth("cards.json", "bill-cards")
      .then((sets) => { cards = sets.filter(Boolean); useCards(); })
      .catch(() => {})  // without them a search still shows every bill
      .then(() => { cardsLoading = false; redraw(); });
  }
  /* The matches, best first and newest first among equals: one pass over the pool, a bucket for each score */
  function search(q, inChamber) {
    const want = query(q), buckets = [];
    for (const b of pool) {
      if (!inChamber(b)) continue;
      const score = relevance(b, want);
      if (score) (buckets[score] || (buckets[score] = [])).push(b);
    }
    return buckets.reverse().flat();
  }
  /* What is typed, worked out once for every bill it is held against */
  function query(q) {
    const code = squash(q), words = spaced(q).trim(), alias = Object.hasOwn(COMMON, words) ? spaced(COMMON[words]) : "";
    return { q, code, isCode: /^(h|s)[a-z]*\d+$/.test(code), alias, whole: " " + words + " ", start: " " + words,
      
      each: words.split(" ").map((w) => w.length === 1 ? " " + w + " " : " " + w),  /* "u.s." is not any u and any s */
      name: "|" + words + "|", nameStart: "|" + words };
  }
  function loadList() {
    listAsked = true;
    const had = manyCongresses;
    downloadBoth("index.json", "bill-index")
      .then((both) => {
        if (both.length > 1 && !both[1]) olderMissing = both[0].congress - 1;
        prepList(both.filter(Boolean));
      })
      .catch(() => { listState = "failed"; })
      .then(() => manyCongresses !== had && !$("q").value.trim() && !show ? repaint() : redraw());  // cards on screen now name their Congress
  }

  /* How well a bill answers a search. 0 is no match. Its own number comes first, then numbers that start that way.
     Then, in this order: how it matched (its title holds what a common name stands for; a name it goes by or whole
     words of its title; the start of words in the title; letters inside the title; only the summary or long title),
     named acts before other titles and "To amend ..." last, and the furthest along. */
  function relevance(b, want) {
    const { q, code } = want;
    if (b._code === code || b._n === code) return 100;
    if (want.isCode && b._code.startsWith(code)) return 99;
    const words = want.start.length > 1;  // not only punctuation
    const has = (text) => words && want.each.every((w) => text.includes(w));
    const names = NICKNAMES.get(b.id) || "";
    let match = 0;
    if (want.alias && b._words.includes(want.alias)) match = 5;
    else if (words && (b._words.includes(want.whole) || b._acr.includes(want.whole) || names.includes(want.name))) match = 4;
    else if (has(b._words) || (words && names.includes(want.nameStart))) match = 3;
    else if (b._title.includes(q)) match = 2;
    else if (b._hay.includes(q) || (want.isCode && b._hay.includes(code)) || has(b._all) || (want.alias && b._all.includes(want.alias))) match = 1;
    return match && match * 15 + b._kind * 5 + b._step;
  }

  /* The counts above the list are running totals: a bill is in every one it got to ("passed both chambers" includes
     the laws), and in one for how it ended, if it has. Tapping a count shows just those bills. */
  const RUNGS = ["first", "second", "cleared"];
  const reach = (b) => b.stage === "law" || b.vetoed || (b.cleared && !concurrent(b)) ? 3 : b.stage === "second" || b.cleared ? 2 : b.stage === "first" ? 1 : 0;
  const endOf = (b) => b.stage === "law" ? "law" : b.vetoed ? "vetoed" : b.rejected ? "rejected" : expired(b) ? "expired" : "";
  const countsOf = (b) => RUNGS.slice(0, reach(b)).concat(b.overridden ? "vetoed" : [], endOf(b) || []);
  const LABELS = { first: "passed at least one chamber", second: "passed both chambers", cleared: "sent or cleared to the President",
    law: "became law", vetoed: "vetoed by the President", rejected: "voted down", expired: "expired" };  // in the order shown
  let show = "";  // the status picked, "" for the whole page
  const PAGE_SIZE = 25;  // bills a status draws, and each "Show more" adds; the data job preloads as many (HOME_COUNT)
  let limit = PAGE_SIZE;  // how many of a status are drawn: "Show more" adds to it
  const figure = (n) => n.toLocaleString("en-US");
  /* "Recently moved": the bills each of these acted on, on the last day it acted. The data job works the groups out
     (moved_groups in scripts/update_bills.py), for both chambers' bills and for each chamber's. */
  const ACTORS = ["Senate", "House", "President"];
  const MOVED_SHOWN = 5;  // bills of a group drawn before "Show more"; the data job preloads as many
  let movedShown = {};  // actor -> how many of its bills are drawn, once "Show more" has added to it
  let poolIds = null, poolById = new Map();
  /* A bill of a group: the page's own, or from the list of every bill once it is here */
  function findBill(id) {
    if (TRACKED.has(id)) return BY_ID.get(id);
    if (listState !== "ready") return null;
    if (poolIds !== pool) { poolIds = pool; poolById = new Map(pool.map((b) => [b.id, b])); }
    return poolById.get(id);
  }
  /* The rows of the three groups: each a heading, its cards and its own "Show more" */
  function movedRows(chamber) {
    const drawnIds = new Set();
    const congress = Math.max(FIRST_CONGRESS, ...(TRACKER.congresses || []));
    return ACTORS.map((name) => {
      const actor = name.toLowerCase(), group = (TRACKER.moved[actor] || {})[chamber];
      if (!group) return "";
      const wanted = group.ids.slice(0, movedShown[actor] || MOVED_SHOWN);
      const bills = wanted.map(findBill).filter(Boolean);
      const missing = bills.length < wanted.length && listState !== "ready";
      if (missing && !listAsked) loadList();
      if (missing && !cardsAsked) loadCards();
      return '<li class="group"><h2>' + partyWord({ congress }, name) + ' <time datetime="' + esc(group.date) + '">' + fmt(group.date) + "</time></h2>" +
        "<span>" + figure(group.ids.length) + (group.ids.length === 1 ? " bill" : " bills") + "</span></li>" +
        bills.map((b) => { const again = drawnIds.has(b.id); drawnIds.add(b.id); return card(b, again ? b.id + "~" + actor : b.id); }).join("") +
        (missing ? '<li class="morerow">' + (listState === "failed" ? "Could not load the rest of these bills. Reload the page to try again." : "Loading more bills\u2026") + "</li>"
          : group.ids.length > wanted.length ? '<li class="morerow"><button type="button" class="more" data-actor="' + actor + '">Show more</button></li>' : "");
    }).join("");
  }

  /* {total, counts} for the whole Congress, from what scripts/update_bills.py counted (each bill once, by where it is
     now), or null from older data */
  function wholeCounts() {
    const sets = TRACKER.counts || [];
    if (!sets.length || !sets.every((set) => "introduced" in set)) return null;
    const counts = {};
    let total = 0;
    const add = (key, n) => { if (n) counts[key] = (counts[key] || 0) + n; };
    for (const set of sets) {
      const n = (key) => set[key] || 0;
      const cleared = n("law") + n("desk") - n("concurrent") + n("vetoed"), second = cleared + n("concurrent") + n("second");
      add("first", second + n("first") + n("rejectedAfterPassing"));
      add("second", second);
      add("cleared", cleared);
      for (const key of ["law", "vetoed", "rejected"]) add(key, n(key));
      add("vetoed", n("overridden"));  // laws now, vetoed on the way
      /* Once its Congress has ended, what had not finished has expired. A bill cleared for the President can still
         be signed, and a simple resolution its chamber agreed to is done, so neither has. */
      if (ended(set)) add("expired", n("second") + n("first") - n("agreed") + n("committee") + n("introduced"));
      total += second + n("first") + n("committee") + n("introduced") + n("rejected");
    }
    return { total, counts };
  }

  /* Keep search, filter and sort in the URL so a filtered view can be shared */
  function readParams() {
    const p = new URLSearchParams(location.search);
    if (p.has("q")) $("q").value = p.get("q");
    /* A value that is not one of the options (a mistyped or old link) is ignored, not shown as a blank box */
    const pick = (id) => { const v = p.get(id); if ([...$(id).options].some((o) => o.value === v)) $(id).value = v; };
    pick("chamber");
    pick("sort");
    if (Object.hasOwn(LABELS, p.get("show"))) show = p.get("show");
  }
  function writeParams() {
    const p = new URLSearchParams();
    if ($("q").value.trim()) p.set("q", $("q").value.trim());
    if ($("chamber").value !== "all") p.set("chamber", $("chamber").value);
    if ($("sort").value !== "buzz") p.set("sort", $("sort").value);
    if (show) p.set("show", show);
    const qs = p.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
  }

  function render() {
    hideTip();
    /* One or two letters match nearly everything, so words are searched from the third; a bill number ("s8", "12") at once */
    const typed = $("q").value.trim().toLowerCase();
    const q = typed.length >= 3 || /\d/.test(typed) ? typed : "";
    const chamber = $("chamber").value;
    const sort = $("sort").value;
    const inChamber = (b) => chamber === "all" || b.origin === chamber;
    /* the same view as is already on screen (a second letter, say) is left alone */
    /* The list of every bill and their cards are downloaded only once someone searches */
    if (q && !listAsked) loadList();
    if (q && !cardsAsked) loadCards();
    if (q && !namesAsked) loadNames();
    if (q && show) { show = ""; markShown(); writeParams(); }  // a search looks through every bill
    $("sort").classList.toggle("on", !q && !show);  // outlined while it is what orders the list
    const grouped = !q && !show && sort === "updated" && !!TRACKER.moved;
    const view = [q, chamber, show, limit, q || show ? listState + carded + cardsLoading : sort, grouped ? listState + carded + cardsLoading + JSON.stringify(movedShown) : ""].join("|");
    if (view === drawn) return;
    drawn = view;
    let rows = [], note = "", matches = "", more = false, groups = "";
    $("sort").disabled = !!q;  // a search is ordered by how well bills match
    if (show) {
      /* the newest of the status: from the preloaded bills, and from every bill once the list is here */
      const found = (listState === "ready" ? pool : newestFirst(BILLS)).filter((b) => inChamber(b) && countsOf(b).includes(show));
      rows = found.slice(0, limit);
      const all = listState === "ready" ? found.length : (wholeCounts()?.counts || {})[show] || found.length;
      more = listState === "ready" ? found.length > rows.length : all > rows.length;
      matches = rows.length + (rows.length === 1 ? " bill shown" : " bills shown");
      if (more && limit > PAGE_SIZE && listState !== "ready") {
        more = false;
        note = listState === "failed" ? "Could not load the rest of these bills. Reload the page to try again." : "Loading more bills\u2026";
      }
    } else if (!q) {
      if (sort === "buzz") {
        rows = BILLS.filter((b) => inChamber(b) && buzzOf(b)).sort((a, b) => (buzzOf(b) - buzzOf(a)) || (pctOf(b) - pctOf(a)));
        note = rows.length ? "Search to find any other bill." : "No bills in the news this past week. Choose Recently moved, or search.";
      } else if (grouped) {
        groups = movedRows(chamber);
        note = "Search to find any other bill.";
      } else {
        /* data from before the groups: the newest of the whole page */
        const moved = newestFirst(BILLS).sort((a, b) => (a.stage === "introduced") - (b.stage === "introduced"));
        rows = moved.slice(0, PAGE_SIZE).filter(inChamber);
        note = "Search to find any other bill.";
      }
    }
    else {
      /* A search looks through every bill, on the page or not, and lists the best match first */
      const found = search(q, inChamber);
      rows = found.slice(0, SHOWN_MAX);
      matches = found.length + (found.length === 1 ? " bill found" : " bills found");
      note = found.length > SHOWN_MAX ? "Showing " + SHOWN_MAX + " of " + found.length + ". Type more to narrow it down." :
        listState === "ready" && !namesLoading ? (olderMissing ? "Could not load the " + ordinal(olderMissing) + " Congress\u2019s bills, so they were not all searched. Reload the page to try again." : "") : listState === "failed" ? "Could not load the full list, so only the bills on this page were searched. Reload the page to try again." : "Searching the rest of Congress\u2026";
    }
    $("found").textContent = matches;  // read out by screen readers
    if (lineObserver) lineObserver.disconnect();
    const held = document.activeElement && document.activeElement.classList.contains("more") && (document.activeElement.dataset.actor || "");
    $("list").innerHTML = groups + rows.map((b) => card(b)).join("") + (more ? '<li class="morerow"><button type="button" class="more">Show more</button></li>' : "") +
      (note ? '<li class="empty">' + note + "</li>" : rows.length || more ? "" : '<li class="empty">No bills match that ' + (q ? "search" : "filter") + ".</li>");
    const again = typeof held === "string" && $("list").querySelector(held ? '.more[data-actor="' + held + '"]' : ".more");
    if (again) again.focus({ preventScroll: true });  // stay at the first new card
    fitSums();
    fitPops();
    alignTwinHeads();
    watchLines($("list"));
  }

  function tally() {
    const whole = wholeCounts(), counts = whole ? whole.counts : {};
    if (!whole) BILLS.forEach((b) => countsOf(b).forEach((k) => { counts[k] = (counts[k] || 0) + 1; }));
    const total = whole ? whole.total : BILLS.length;
    if (show && !counts[show]) { show = ""; writeParams(); }  // newer data moved the last one on
    const parts = Object.keys(LABELS).filter((k) => counts[k]).map((k) =>
      '<button type="button" data-show="' + k + '" class="' + (k === "law" ? "law" : k === "rejected" || k === "vetoed" ? "bad" : "") + '"><b>' + figure(counts[k]) + "</b> " + LABELS[k] + "</button>");
    const held = $("tally").contains(document.activeElement) && document.activeElement.dataset.show;
    $("tally").innerHTML = '<span class="total"><button type="button" data-show=""><b>' + figure(total) + "</b> bills" + (whole ? " introduced</button>. Search to find any of them.</span>" : " loaded</button>. Search to load more.</span>") + '<span class="parts">' + parts.join("") + "</span>";
    markShown();
    if (typeof held === "string") { const b = $("tally").querySelector('[data-show="' + held + '"]'); if (b) b.focus(); }
  }
  function markShown() {
    $("tally").querySelectorAll(".parts button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.show === show));
  }
  $("list").addEventListener("click", (e) => {
    const button = e.target.closest(".more");
    if (!button) return;
    const actor = button.dataset.actor;
    if (actor) movedShown[actor] = (movedShown[actor] || MOVED_SHOWN) + PAGE_SIZE;
    else limit += PAGE_SIZE;
    if (!listAsked) loadList();
    if (!cardsAsked) loadCards();
    repaint(false);
  });
  /* A count shows its bills alone, so it clears the search and the chamber menu: as many are listed as it says.
     Tapping it again, or the total, brings the whole page back. */
  $("tally").addEventListener("click", (e) => {
    const t = e.target.closest("button");
    if (!t) return;
    show = t.dataset.show === show ? "" : t.dataset.show;
    limit = PAGE_SIZE;
    clearTimeout(typing);
    $("q").value = ""; $("chamber").value = "all";
    markShown(); writeParams(); render();
  });

  function key() {
    $("key").innerHTML = STAGES.map((s, i) =>
      "<li><b>" + (i + 1) + "</b><span><strong>" + esc(s.name) + ".</strong> " + esc(s.desc) + "</span></li>").join("");
  }

  /* Tooltip: hover, focus or tap a segment to see what happened at that step */
  const tip = document.createElement("div");
  tip.id = "tip";
  tip.hidden = true;
  tip.setAttribute("aria-hidden", "true");
  document.body.appendChild(tip);

  function showTip(el) {
    const b = BY_ID.get(el.dataset.bill);
    const i = Number(el.dataset.i);
    if (!tipText(b, i)) { hideTip(); return; }  // a step not reached has no tooltip
    const v = tipView(b, i);
    /* A line that opens with House, Senate or the President colors that word by who controls it.
       Other lines stay plain. */
    const line = (l) => {
      const m = l.match(/^(House|Senate|President)\b([\s\S]*)$/);
      return m ? partyWord(b, m[1]) + rich(m[2]) : rich(l);
    };
    tip.innerHTML = v.plain ? rich(v.text) : v.text.split("\n").map(line).join("<br>");
    tip.hidden = false;
    fit(tip);
    tippingCard = el.closest(".card");
    tippingCard.classList.add("tipping");  // hides that card's default popup while this tooltip shows
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, window.innerWidth - w - 8)) + "px";
    tip.style.top = (r.top - h - 8 < 8 ? r.bottom + 8 : r.top - h - 8) + "px";
  }
  let tippingCard = null;
  function hideTip() {
    if (!tip.hidden) tip.hidden = true;
    if (tippingCard) { tippingCard.classList.remove("tipping"); tippingCard = null; }
  }

  $("list").addEventListener("mouseover", (e) => { const h = e.target.closest(".hit"); if (h) showTip(h); });
  $("list").addEventListener("mouseout", (e) => {
    if (e.target.closest(".hit") && !(e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest(".hit"))) hideTip();
  });
  $("list").addEventListener("focusin", (e) => { const h = e.target.closest(".hit"); if (h) showTip(h); });
  $("list").addEventListener("focusout", hideTip);
  /* History sits above the latest update; opening it fills in below, so the latest update never moves */
  document.addEventListener("click", (e) => {
    const t = e.target.closest && e.target.closest(".histtoggle");
    if (!t) return;
    const open = t.getAttribute("aria-expanded") !== "true";
    t.setAttribute("aria-expanded", open);
    $(t.getAttribute("aria-controls")).hidden = !open;
  });
  /* "More" shows the whole description and its link to the bill on Congress.gov */
  document.addEventListener("click", (e) => {
    const t = e.target.closest && e.target.closest(".fulltoggle");
    if (!t) return;
    const open = t.getAttribute("aria-expanded") !== "true";
    const p = $(t.getAttribute("aria-controls"));
    t.setAttribute("aria-expanded", open);
    t.textContent = open ? "Less" : "More";
    t.hidden = false;  // a list drawn again while it is open measures no button of its own
    p.classList.toggle("full", open);
    p.querySelector(".sumlink").hidden = !open;
  });
  /* "View companion" opens the companion's line under the bill's own; it is not remembered across searches */
  document.addEventListener("click", (e) => {
    const t = e.target.closest && e.target.closest(".twintoggle");
    if (!t) return;
    const open = t.getAttribute("aria-expanded") !== "true";
    const box = $(t.getAttribute("aria-controls"));
    t.setAttribute("aria-expanded", open);
    t.textContent = open ? "Hide companion" : "View companion";
    if (open && !box.querySelector(".meter")) { box.insertAdjacentHTML("beforeend", meter(BY_ID.get(box.closest(".card").dataset.id).twin, true)); watchLines(box); }
    box.hidden = !open;
    if (open) { fitPops(); layoutTwin(box); }  // fit once the box is visible: a hidden popup has no width to measure
  });
  /* A short list leaves most bills out: one that a link names is searched for, which draws its card */
  function searchFor(id) {
    const b = BY_ID.get(id);
    if (!b || $("q").value.trim() || document.getElementById(id)) return;  // never over what is being searched
    $("q").value = b.number;
    writeParams(); render();
  }
  /* The companion's number goes to its own card. If the current search or filter hides that card, clear them first,
     and search for it when the list without them leaves it out too. */
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest(".twinlink");
    const id = a && a.getAttribute("href").slice(1);
    if (!a || document.getElementById(id)) return;
    e.preventDefault();
    $("q").value = ""; $("chamber").value = "all"; show = "";
    markShown(); writeParams(); render();
    searchFor(id);
    location.hash = id;
  });
  document.addEventListener("click", (e) => { const h = e.target.closest && e.target.closest(".hit"); if (h) showTip(h); else hideTip(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });
  window.addEventListener("scroll", hideTip, { passive: true });

  ["chamber", "sort"].forEach((id) => $(id).addEventListener("change", () => { movedShown = {}; writeParams(); render(); }));
  let typing = 0;
  $("q").addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(() => { writeParams(); render(); }, TYPING_MS); });

  /* The vote watcher's file (worker/). An open page reads it every 10 seconds while a vote is on, otherwise once a
     minute, and falls back to the GitHub copy. A test can set another address first; empty: off. */
  const LIVE_URL = window.LIVE_URL ?? "https://donna-live.pages.dev/live.json";
  const FALLBACK_URL = "data/live.json";
  let github = window.LIVE || {}, watched = null, shown = "";
  const older = (copy, than) => !!than && !!than.checkedAt && !((copy.checkedAt || "") >= than.checkedAt);

  /* The stage an official vote in this chamber would move the bill to, or "" if the bill is not waiting on it */
  function waitingFor(b, chamber) {
    const station = String(chamber).toLowerCase() === b.origin ? "first" : "second";
    const ready = station === "first" ? b.stage === "introduced" || b.stage === "committee" : b.stage === "first";
    return ready && !b.vetoed && !b.rejected ? station : "";
  }
  /* The GitHub copy and the watcher's: the newer note wins for each bill, and the newer file says when a chamber meets */
  function combined() {
    if (!watched) return github;
    const bills = Object.assign({}, github.bills);
    Object.entries(watched.bills || {}).forEach(([id, n]) => { if (!bills[id] || !(bills[id].at > n.at)) bills[id] = n; });
    const newest = older(watched, github) ? github : watched;
    return { bills, houseNext: newest.houseNext, senateNext: newest.senateNext, reports: watched.reports || [], results: watched.results || [] };
  }
  /* An official passage vote moves the line without waiting for Congress.gov. News never does. */
  function applyResults(results) {
    results.filter((r) => r.passed).forEach((r) => {
      const b = BY_ID.get(r.bill), station = b && waitingFor(b, r.chamber);
      if (!station) return;
      b.stage = station;
      b.stalled = "";  // it passed, so the vote it had lost no longer stands in its way
      b.tips = Object.assign({}, b.tips, { [station]: r.note });
      prep(b);
    });
  }
  const contents = (live) => JSON.stringify([live.bills, live.houseNext, live.senateNext, live.reports, live.results]);
  function update() {
    const live = combined(), now = contents(live);
    if (now === shown) return;
    shown = now;
    window.LIVE = live;
    applyResults(live.results || []);
    tally();
    repaint();
  }
  const read = (url) => fetch(url, { cache: "no-store", signal: AbortSignal.timeout && AbortSignal.timeout(8000) }).then((r) => r.ok ? r.json() : Promise.reject(new Error(r.status)));
  let liveTimer = 0, reading = false;
  function readLive() {
    if (reading) return;
    reading = true;
    clearTimeout(liveTimer);
    /* A server can hand out an older copy for a while after a newer one: those are ignored */
    read(LIVE_URL)
      .then((copy) => { if (copy.checkedAt && !older(copy, watched)) watched = copy; })
      .catch(() => read(FALLBACK_URL).then((copy) => { if (!older(copy, github)) github = copy; }))
      .then(update)
      .catch(() => {})  // neither answered: keep what is on screen
      .then(() => {
        reading = false;
        if (!document.hidden) liveTimer = setTimeout(readLive, watched && watched.voteOn ? 10e3 : 60e3);
      });
  }

  function showAsOf() {
    if (!TRACKER.generatedAt) return;
    const when = new Date(TRACKER.generatedAt).toLocaleString("en-US", { month: "long", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" });
    $("asof").textContent = "Last update: " + when + ".";
  }
  /* Newer files from Cloudflare (js/data.js), taken into the page that is already drawn */
  function refresh({ TRACKER: tracker, LIVE: live, BUZZ: buzz }) {
    if (live && !older(live, github)) github = live;
    if (buzz) { BUZZ = buzz.counts || {}; HEADLINES = buzz.headlines || {}; }
    if (tracker) {
      TRACKER = tracker;
      BILLS = tracker.bills;
      indexBills();
      if (lists) prepList(lists); else { pool = newestFirst(BILLS); countCongresses(); }
        showAsOf();
    }
    if (tracker || buzz) shown = "";  // draw again even with the same floor notes
    update();
    if (!jumped) jumped = jump();
  }
  /* Jump to a bill when the page opens with #billid. False: the bill is not on the page (yet). */
  function jump() {
    if (location.hash) searchFor(location.hash.slice(1));
    const el = location.hash && document.getElementById(location.hash.slice(1));
    if (el) requestAnimationFrame(() => el.scrollIntoView());
    return !!el;
  }
  showAsOf();
  /* Size a bubble to the text it shows (plus slack), using the font the browser really loaded */
  const measure = document.createElement("canvas").getContext("2d");
  const fitPill = (el, text, slack) => {
    const cs = getComputedStyle(el);
    measure.font = cs.font;
    const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth);
    el.style.width = Math.ceil(measure.measureText(text).width + pad + slack) + "px";
  };
  const fitPills = () => {
    fitPill($("q"), $("q").placeholder, 24);
    fitPill($("sort"), $("sort").selectedOptions[0].text, 8);  // the option shown, not the longest one
  };
  const relayout = () => { fitSums(); alignTwinHeads(); document.querySelectorAll(".twin:not([hidden])").forEach(layoutTwin); keepInside([...document.querySelectorAll(".pop")]); };
  const refit = () => { popWidths.clear(); fitPops(); relayout(); fitPills(); };  // text widths change once the web font loads
  fitPills();
  let frame = 0;
  window.addEventListener("resize", () => { popWidths.clear(); cancelAnimationFrame(frame); frame = requestAnimationFrame(relayout); });  // once per frame
  $("sort").addEventListener("change", fitPills);
  if (document.fonts) { document.fonts.ready.then(refit); document.fonts.addEventListener("loadingdone", refit); }
  applyResults((window.LIVE && window.LIVE.results) || []);
  readParams();
  tally();
  key();
  render();
  shown = contents(github);
  if (LIVE_URL) {
    readLive();
    document.addEventListener("visibilitychange", () => { if (document.hidden) clearTimeout(liveTimer); else readLive(); });
  }

  let jumped = jump();
  (window.DATA_NEWER || Promise.resolve({})).then(refresh);
})();
