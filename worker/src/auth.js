/* The GitHub job proves who it is with the token GitHub signs for each run, so there is no shared password to keep. */
const ISSUER = "https://token.actions.githubusercontent.com";
export const AUDIENCE = "donna-vote-watcher";
const REPOSITORY = "MaxW1050/Donna-s-busy";

const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const json = (s) => JSON.parse(new TextDecoder().decode(bytes(s)));

export async function allowed(header, fetcher = fetch, now = Date.now()) {
  try {
    const [head, claims, signature] = header.match(/^Bearer (.+)$/)[1].split(".");
    const c = json(claims);
    if (c.iss !== ISSUER || c.aud !== AUDIENCE || c.repository !== REPOSITORY || c.ref !== "refs/heads/main" || !(c.exp * 1000 > now)) return false;
    const { keys } = await (await fetcher(ISSUER + "/.well-known/jwks", { signal: AbortSignal.timeout(10e3) })).json();
    const jwk = keys.find((k) => k.kid === json(head).kid);
    const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    return await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, bytes(signature), new TextEncoder().encode(head + "." + claims));
  } catch {
    return false;
  }
}
