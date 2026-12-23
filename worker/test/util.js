import { readFileSync } from "node:fs";
export const fixture = (p) => readFileSync(new URL("../../tests/fixtures/" + p, import.meta.url), "utf8");
/* One floor entry, shaped like the Clerk's XML */
export const act = (time, desc, item = "") =>
  `<floor_action act-id="H0" unique-id="1"><action_time for-search="20261216T${time}">x</action_time>${item ? `<action_item>${item}</action_item>` : ""}<action_description>\n${desc}\n</action_description></floor_action>`;
export const day = (acts, head = "") => `<legislative_activity>${head}<floor_actions>${acts.slice().reverse().join("")}</floor_actions></legislative_activity>`;
export const at = (t) => Date.parse(`2026-12-16T${t}-05:00`);
