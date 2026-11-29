// API service desk: one Vercel serverless function grown level by level (final = level 6).
// CODE and KEY come from the lab task (mz.lab(spot, "task")): set them as env vars, never commit them.
//   L1 GET /verify -> {"code"}            L2 POST /total (sum price×qty, ketchup free, +₹15 fee if any item)
//   L3 400 {"error"} on bad JSON / items not a list / qty not whole ≥1 / negative price; [] -> 0, no fee
//   L4 X-Api-Key required on everything except /verify (401)
//   L5 POST /orders idempotent by order_id (201 new, 200 repeat) + GET /orders/summary {count, revenue}
//   L6 coupon "<CODE>" = 10% off items before the fee, rounded half up (code given in the task)
const CODE = process.env.SVC_CODE;
const KEY = process.env.SVC_KEY;
const COUPON = process.env.SVC_COUPON || "";
const ORDERS = globalThis.__orders || (globalThis.__orders = new Map()); // warm instance memory was enough
async function body(req) { let b; try { b = req.body; } catch (e) { return { __bad: true }; }
  if (b && typeof b === "object" && !Buffer.isBuffer(b)) return b;
  let s = typeof b === "string" ? b : Buffer.isBuffer(b) ? b.toString() : "";
  if (!s) { try { for await (const c of req) s += c; } catch {} }
  if (!s) return { __bad: true }; try { return JSON.parse(s); } catch { return { __bad: true }; } }
function total(b) {
  if (!b || b.__bad || typeof b !== "object" || Array.isArray(b)) return { err: "body is not JSON" };
  if (!Array.isArray(b.items)) return { err: "items must be a list" };
  let t = 0;
  for (const it of b.items) {
    if (!it || typeof it !== "object") return { err: "bad item" };
    const q = it.qty, pr = it.price;
    if (typeof q !== "number" || !Number.isInteger(q) || q < 1) return { err: "qty must be a whole number >= 1" };
    if (typeof pr !== "number" || !Number.isFinite(pr) || pr < 0) return { err: "price must not be negative" };
    t += (it.sku === "ketchup" ? 0 : pr) * q;
  }
  if (COUPON && b.coupon === COUPON) t = Math.floor(t * 0.9 + 0.5 + 1e-9);
  if (b.items.length) t += 15;
  return { t };
}
module.exports = async (req, res) => {
  const p = new URL(req.url, "http://x").pathname.replace(/\/$/, "");
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "*");
  res.setHeader("Access-Control-Allow-Methods", "*");
  res.setHeader("Content-Type", "application/json");
  const send = (o, st = 200) => res.status(st).end(JSON.stringify(o));
  if (req.method === "OPTIONS") return send({});
  if (p === "/verify") return send({ code: CODE });
  if (req.headers["x-api-key"] !== KEY) return send({ error: "unauthorized" }, 401);
  if (p === "/total") { const r = total(await body(req)); return r.err ? send({ error: r.err }, 400) : send({ total: r.t }); }
  if (p === "/orders/summary") { let rev = 0; for (const v of ORDERS.values()) rev += v; return send({ count: ORDERS.size, revenue: rev }); }
  if (p === "/orders" && req.method === "POST") {
    const b = await body(req); const r = total(b); if (r.err) return send({ error: r.err }, 400);
    const id = b.order_id; if (id === undefined || id === null || id === "") return send({ error: "order_id required" }, 400);
    const k = String(id); if (ORDERS.has(k)) return send({ order_id: id, total: ORDERS.get(k) }, 200);
    ORDERS.set(k, r.t); return send({ order_id: id, total: r.t }, 201);
  }
  send({ error: "not found", path: p }, 404);
};
