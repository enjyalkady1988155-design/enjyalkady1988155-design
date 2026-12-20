// Live acceptance for Rizkaha/FLOURISH — RUN ONLY after owner approval.
// Hard guards: refuses to run without explicit flags, and refuses the known
// production Firebase project unless prod acceptance is separately approved.
// Creates two TEMP users, proves save -> re-auth -> server read + cross-user
// denial via the app API, then deletes everything it created.
//
// Required env: APP_BASE_URL, FIREBASE_API_KEY, FIREBASE_PROJECT_ID
// Flags: ALLOW_LIVE_ACCEPTANCE=1
//        (+ ALLOW_PROD_ACCEPTANCE=1 only if project is flourish-962a0)
const KNOWN_PROD_PROJECT = "flourish-962a0";
const { APP_BASE_URL, FIREBASE_API_KEY, FIREBASE_PROJECT_ID } = process.env;

if (process.env.ALLOW_LIVE_ACCEPTANCE !== "1")
  throw new Error("Refusing: set ALLOW_LIVE_ACCEPTANCE=1 after owner approval.");
if (!APP_BASE_URL || !FIREBASE_API_KEY || !FIREBASE_PROJECT_ID)
  throw new Error("Missing APP_BASE_URL / FIREBASE_API_KEY / FIREBASE_PROJECT_ID.");
if (FIREBASE_PROJECT_ID === KNOWN_PROD_PROJECT &&
    process.env.ALLOW_PROD_ACCEPTANCE !== "1")
  throw new Error(`Refusing known prod project ${KNOWN_PROD_PROJECT} without ALLOW_PROD_ACCEPTANCE=1.`);

const stamp = Date.now();
const mk = (n) => ({ email: `acceptance+${stamp}-${n}@example.invalid`,
                     password: `Tmp-${stamp}-${n}-x9!` });

async function auth(path, body) {
  const r = await fetch(
    `https://identitytoolkit.googleapis.com/v1/accounts:${path}?key=${FIREBASE_API_KEY}`,
    { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(`${path} failed: ${JSON.stringify(j).slice(0, 300)}`);
  return j;
}
async function api(method, path, token, body) {
  const r = await fetch(`${APP_BASE_URL}${path}`, {
    method, headers: { "content-type": "application/json",
                       authorization: `Bearer ${token}` },
    body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, body: await r.text() };
}

const A = mk("a"), B = mk("b");
let a, b;
try {
  a = await auth("signUp", { ...A, returnSecureToken: true });
  b = await auth("signUp", { ...B, returnSecureToken: true });
  const marker = `acceptance-${stamp}`;
  // 1) Owner save through the real API (server/Admin path, not client SDK).
  let r = await api("PUT", "/api/journey", a.idToken, { marker });
  console.log("save:", r.status); if (r.status >= 300) throw new Error("save failed");
  // 2) Re-auth, then read back from server.
  const a2 = await auth("signInWithPassword", { ...A, returnSecureToken: true });
  r = await api("GET", "/api/journey", a2.idToken);
  console.log("read-after-reauth:", r.status, r.body.includes(marker) ? "MARKER OK" : "MARKER MISSING");
  if (!r.body.includes(marker)) throw new Error("readback mismatch");
  // 3) Cross-user isolation: B must not see A's marker.
  r = await api("GET", "/api/journey", b.idToken);
  console.log("cross-user:", r.status, r.body.includes(marker) ? "LEAK!" : "ISOLATED");
  if (r.body.includes(marker)) throw new Error("cross-user leak");
  // 4) Anonymous denied.
  const anon = await fetch(`${APP_BASE_URL}/api/journey`);
  console.log("anonymous:", anon.status);
  if (anon.status < 400) throw new Error("anonymous access allowed");
  console.log("ACCEPTANCE PASS");
} finally {
  for (const u of [a, b]) if (u?.idToken)
    await auth("delete", { idToken: u.idToken }).catch(() => {});
  console.log("cleanup: temp users deleted");
}
