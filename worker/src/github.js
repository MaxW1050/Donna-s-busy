/* Starting one of this repository's GitHub jobs by hand, the way the Actions tab does. GH_TOKEN may only run
   this repository's jobs. */
const API = "https://api.github.com/repos/MaxW1050/Donna-s-busy/actions/workflows/";

export async function dispatch(env, workflow, fetcher = fetch) {
  try {
    const res = await fetcher(API + workflow + "/dispatches", {
      method: "POST", body: JSON.stringify({ ref: "main" }), signal: AbortSignal.timeout(10000),
      headers: { Authorization: "Bearer " + env.GH_TOKEN, Accept: "application/vnd.github+json", "User-Agent": "bill-tracker-vote-watcher" },
    });
    if (!res.ok) console.log(workflow + " not started: " + res.status);
  } catch (e) { console.log(workflow + " not started: " + e.message); }
}
