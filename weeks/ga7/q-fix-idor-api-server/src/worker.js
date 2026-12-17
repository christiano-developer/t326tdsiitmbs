// Notes API, fixed: strict Bearer auth, ownership check, exact-match preview allowlist.
// Replace tokens, users, ids and texts with the ones on your exam page.
const USERS = new Map([
  ["tok_ALICE", "alice"],
  ["tok_BOB", "bob"],
]);

const NOTES = new Map([
  ["101", { owner: "alice", text: "alice note 1" }],
  ["202", { owner: "bob", text: "bob note 1" }],
]);

const PREVIEW_URL = "https://example.com/";

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const notFound = () => json({ error: "not found" }, 404);

// Maps (not plain objects) so "constructor" or "__proto__" never resolves to a user or note.
function authenticate(request) {
  const match = /^Bearer (\S+)$/.exec(request.headers.get("Authorization") ?? "");
  return match ? USERS.get(match[1]) : undefined;
}

export default {
  async fetch(request) {
    const user = authenticate(request);
    if (!user) return json({ error: "unauthorised" }, 401);
    if (request.method !== "GET") return json({ error: "method not allowed" }, 405);

    const url = new URL(request.url);

    if (url.pathname.startsWith("/notes/")) {
      const id = url.pathname.slice("/notes/".length);
      const note = NOTES.get(id);
      // Missing and not-yours are deliberately the same response.
      if (!note || note.owner !== user) return notFound();
      return json({ id: Number(id), owner: note.owner, text: note.text });
    }

    if (url.pathname === "/preview") {
      const values = url.searchParams.getAll("url");
      if (values.length !== 1 || values[0] !== PREVIEW_URL) return json({ error: "url not allowed" }, 400);
      try {
        const res = await fetch(PREVIEW_URL, { redirect: "manual" });
        return json({ status: res.status });
      } catch {
        return json({ error: "preview failed" }, 502);
      }
    }

    return notFound();
  },
};
