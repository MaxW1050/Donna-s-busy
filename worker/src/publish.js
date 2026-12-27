/* Publishes the live files as static files on Cloudflare Pages: the same direct-upload steps the wrangler tool uses.
   `files` is {path: JSON text}. All go in one deployment, because a deployment replaces every file.
   Returns false when no publishing token is set; the live file is then only served by the watcher itself. */
const API = "https://api.cloudflare.com/client/v4";
const HEADERS = "/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: no-cache\n";

export async function publish(env, files, fetcher = fetch) {
  if (!env.PAGES_TOKEN || !env.CF_ACCOUNT_ID || !env.PAGES_PROJECT) return false;
  const project = `${API}/accounts/${env.CF_ACCOUNT_ID}/pages/projects/${env.PAGES_PROJECT}`;
  const call = async (url, token, init = {}) => {
    const res = await fetcher(url, { ...init, headers: { Authorization: "Bearer " + token, ...init.headers }, signal: AbortSignal.timeout(20e3) });
    if (!res.ok) throw new Error("publish: " + url.slice(API.length) + " answered " + res.status);
    return (await res.json()).result;
  };
  const post = (body) => ({ method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });

  const manifest = {}, assets = new Map();  // by hash, so files that read the same are sent once
  for (const [path, text] of Object.entries(files)) {
    const bytes = new TextEncoder().encode(text);
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const hash = [...new Uint8Array(digest)].slice(0, 16).map((b) => b.toString(16).padStart(2, "0")).join("");
    const value = btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join(""));
    manifest[path] = hash;
    assets.set(hash, { key: hash, value, metadata: { contentType: "application/json" }, base64: true });
  }

  const { jwt } = await call(project + "/upload-token", env.PAGES_TOKEN);
  await call(API + "/pages/assets/upload", jwt, post([...assets.values()]));
  const form = new FormData();
  form.append("manifest", JSON.stringify(manifest));
  form.append("_headers", new File([HEADERS], "_headers"));
  await call(project + "/deployments", env.PAGES_TOKEN, { method: "POST", body: form });
  return true;
}
