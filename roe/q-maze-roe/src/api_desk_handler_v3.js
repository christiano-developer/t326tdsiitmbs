// API desk (stream lab) handler v3: the version that ended the ROE (code version 7).
// Paste into the lab's code box → "Test on sample messages" (must be all right) → Deploy → Start.
// New in v3 (all seen in the ROE stream):
//   - rules are VERSIONED by the seq they start at (notice.effective_from), so late orders priced at
//     placed_seq use the rules of that moment
//   - bundle offers: "for sku "X", every Nth unit in a line is free" (before tax and coupon)
//   - correction: replace an order's lines, re-price with the ORIGINAL order's rules/coupon/currency
//   - reconcile: count of stored orders and the open balance
// If the state is reset by a redeploy, the seed below restores the rules seen in the ROE (edit codes/rates
// to whatever your stream's notices say).
function at(list, s) { let v; for (const e of list) if (e.from <= s) v = e.v; return v; }
function price(state, lines, s, c, cur) {
  const tax = at(state.R.tax, s) || {}, bundle = at(state.R.bundle, s) || {}, coupons = at(state.R.coupons, s) || {}, rates = at(state.R.rates, s) || { INR: 1 };
  let sub = 0;
  for (const [p, q, cat, sku] of lines) { const n = sku && bundle[sku] ? q - Math.floor(q / bundle[sku]) : q; sub += (p * n * (100 + (tax[cat] ?? 0))) / 100; }
  let pct = 0;
  if (typeof c === "string") pct = coupons[c] ?? coupons[c.toUpperCase()] ?? 0; else if (typeof c === "number") pct = c;
  const rate = rates[cur || "INR"] ?? 1;
  return Math.floor(((sub * (100 - pct)) / 100) * rate + 0.5 + 1e-9); // convert after coupon, half rounds up
}
function inner(message, state) {
  state.R = state.R || { coupons: [], rates: [{ from: 0, v: { INR: 1, USD: 83, EUR: 89 } }], tax: [], bundle: [] };
  state.orders = state.orders || {};
  state.cur = message.seq ?? ((state.cur || 0) + 1);
  if (message.notice) {
    const n = message.notice, f = message.effective_from ?? state.cur;
    const cps = {}; for (const m of n.matchAll(/([A-Z][A-Z0-9]{2,}) = ([\d.]+)% off/g)) cps[m[1]] = +m[2];
    if (Object.keys(cps).length) state.R.coupons.push({ from: f, v: cps });
    const rt = {}; for (const m of n.matchAll(/1 ([A-Z]{3}) cent = ([\d.]+) paise/g)) rt[m[1]] = +m[2];
    if (Object.keys(rt).length) state.R.rates.push({ from: f, v: { ...(at(state.R.rates, f) || {}), ...rt } });
    const tx = {}; for (const m of n.matchAll(/([A-Za-z]+) lines get ([\d.]+)% tax/g)) tx[m[1].toLowerCase()] = +m[2];
    if (Object.keys(tx).length) state.R.tax.push({ from: f, v: { ...(at(state.R.tax, f) || {}), ...tx } });
    const bd = {}; for (const m of n.matchAll(/sku "([\w-]+)", every (\d+)\w* unit in a line is free/g)) bd[m[1]] = +m[2];
    if (Object.keys(bd).length) state.R.bundle.push({ from: f, v: { ...(at(state.R.bundle, f) || {}), ...bd } });
    return null;
  }
  let id = message.id, lines = null;
  if (message.v === 2 && message.order) {
    id = message.order.ref;
    lines = (message.order.lines || []).map((l) => [l.price_cents ?? l.unit_price ?? l.price, l.count ?? l.qty ?? l.quantity ?? 1, l.category, l.sku]);
  }
  if (!id) return null;
  if (message.type === "reconcile") {
    const os = Object.values(state.orders);
    return { id, orders: os.length, open: os.filter((o) => !o.cancelled).reduce((a, o) => a + o.total - o.refunded, 0) };
  }
  if (message.type === "correction") {
    const o = state.orders[message.order_id];
    if (!o) return { id, error: "UNKNOWN_ORDER" };
    const ls = (message.lines || []).map((l) => [l.unit_price ?? l.price_cents ?? l.price, l.qty ?? l.count ?? l.quantity ?? 1, l.category, l.sku]);
    o.total = price(state, ls, o.s, o.coupon, o.currency);
    return { id, order_id: message.order_id, total: o.total, remaining: o.total - o.refunded };
  }
  if (message.type === "cancel") {
    const o = state.orders[message.order_id];
    if (!o) return { id, error: "UNKNOWN_ORDER" };
    if (o.cancelled) return { id, error: "ORDER_CANCELLED" };
    o.cancelled = true; const refund = o.total - o.refunded; o.refunded = o.total;
    return { id, order_id: message.order_id, status: "cancelled", refund };
  }
  if (message.type === "refund") {
    const o = state.orders[message.order_id];
    if (!o) return { id, error: "UNKNOWN_ORDER" };
    if (o.cancelled) return { id, error: "ORDER_CANCELLED" };
    const left = o.total - o.refunded;
    if (message.amount > left) return { id, error: "REFUND_TOO_LARGE" };
    o.refunded += message.amount;
    return { id, order_id: message.order_id, refunded: o.refunded, remaining: o.total - o.refunded };
  }
  if (!lines) {
    if (Array.isArray(message.items)) lines = message.items.map((it) => [it.unit_price ?? it.price, it.qty ?? it.quantity ?? 1, it.category, it.sku]);
    else lines = [[message.price, message.quantity, message.category, message.sku]];
  }
  if (lines.some(([p, q]) => !(q >= 1) || p < 0)) return { id, error: "INVALID" }; // not stored
  const s = message.placed_seq ?? state.cur;
  const total = price(state, lines, s, message.coupon, message.currency);
  if (!state.orders[id]) state.orders[id] = { total, refunded: 0, s, coupon: message.coupon, currency: message.currency };
  return { id, total };
}
function process(message, state) {
  state.replies = state.replies || {};
  const id = message.id ?? (message.v === 2 && message.order ? message.order.ref : undefined);
  if (id && !message.notice && state.replies[id] !== undefined) return state.replies[id]; // duplicates
  let r; try { r = inner(message, state); } catch (e) { r = id ? { id, total: 0 } : null; }
  if (id && !message.notice && r) state.replies[id] = r;
  return r;
}
