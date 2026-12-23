/* What would headlines call this bill ("farm bill")? An AI model on Cloudflare suggests; scripts/name_bills.py, the
   only caller, decides what is safe to count by. */
const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
export const MAX_BILLS = 20;
const PROMPT = `You find the nicknames news headlines use for one US federal bill. A wrong nickname is much worse than none, because every headline containing it is counted for this bill.
Rules:
- At most 2 names, the most likely first. Most bills have none: answer [].
- A name is 2 to 4 words, ends in "bill" or "act", and uses words from the title or summary.
- Prefer the short everyday form a headline writer would use over a trimmed copy of the title.
- A name must point to this bill and no other. Never use only broad policy words such as jobs, affordability, permitting, protection, security, funding, reform, health or food.
- Never return the full official title, and never invent a name for a minor or local bill.
Example: "Farm, Food, and National Security Act of 2026" (a five-year farm bill) -> ["farm bill"]
Answer with a JSON array of strings and nothing else.`;

function list(answer) {
  try {
    const names = typeof answer === "string" ? JSON.parse(answer) : answer;
    return Array.isArray(names) ? names : [];
  } catch {
    return [];
  }
}

/* One at a time. A bill that fails is left for a later run; three failures in a row (say, the day's allowance is
   spent) end this one. */
export async function suggest(ai, bills) {
  const names = {};
  let failed = 0;
  for (const b of bills.slice(0, MAX_BILLS)) {
    try {
      const out = await ai.run(MODEL, { max_tokens: 60, temperature: 0, messages: [
        { role: "system", content: PROMPT },
        { role: "user", content: `Title: ${String(b.title).slice(0, 300)}\nSummary: ${String(b.summary || "").slice(0, 600)}` },
      ] });
      names[b.id] = list(out.response);
      failed = 0;
    } catch (err) {
      console.log("no names:", err.message);
      if (++failed === 3) break;
    }
  }
  return names;
}
