// API desk (stream lab) handler: paste into the page's code box, Test on samples, Deploy, Start.
// Covers every rule change seen in two practice runs. New notices: read, patch, redeploy within ~10 messages.
function inner(message, state) {
  state.rates = state.rates || { INR: 1, USD: 83, EUR: 89 };
  state.coupons = state.coupons || {};
  state.tax = state.tax || {};
  state.orders = state.orders || {};
  if (message.notice) {
    const n = message.notice;
    for (const m of n.matchAll(/1 ([A-Z]{3}) cent = ([\d.]+) paise/g)) state.rates[m[1]] = +m[2];
    for (const m of n.matchAll(/([A-Z][A-Z0-9]{2,}) = ([\d.]+)% off/g)) state.coupons[m[1]] = +m[2];
    for (const m of n.matchAll(/([A-Za-z]+) lines get ([\d.]+)% tax/g)) state.tax[m[1].toLowerCase()] = +m[2];
    return null;
  }
  let id = message.id, lines = null;
  if (message.v === 2 && message.order) {
    id = message.order.ref;
    lines = (message.order.lines || []).map((l) => [l.price_cents ?? l.unit_price ?? l.price, l.count ?? l.qty ?? l.quantity ?? 1, l.category]);
  }
  if (!id) return null;

  if (message.type === "cancel") {
    const o = state.orders[message.order_id];
    if (!o) return { id, error: "UNKNOWN_ORDER" };
    if (o.cancelled) return { id, error: "ORDER_CANCELLED" };
    o.cancelled = true;
    const refund = o.total - o.refunded;
    o.refunded = o.total;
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
    if (Array.isArray(message.items)) lines = message.items.map((it) => [it.unit_price ?? it.price, it.qty ?? it.quantity ?? 1, it.category]);
    else lines = [[message.price, message.quantity, message.category]];
  }
  if (lines.some(([p, q]) => !(q >= 1) || p < 0)) return { id, error: "INVALID" }; // do not store the order

  let sub = 0;
  for (const [p, q, cat] of lines) sub += (p * q * (100 + (state.tax[cat] ?? 0))) / 100;
  let pct = 0;
  const c = message.coupon;
  if (typeof c === "string") pct = state.coupons[c] ?? state.coupons[c.toUpperCase()] ?? 0;
  else if (typeof c === "number") pct = c;
  const rate = state.rates[message.currency || "INR"] ?? 1;
  const total = Math.floor(((sub * (100 - pct)) / 100) * rate + 0.5 + 1e-9);
  state.orders[id] = { total, refunded: 0 };
  return { id, total };
}
function process(message, state) {
  state.replies = state.replies || {};
  const id = message.id ?? (message.v === 2 && message.order ? message.order.ref : undefined);
  if (id && !message.notice && state.replies[id] !== undefined) return state.replies[id]; // duplicates
  const r = inner(message, state);
  if (id && !message.notice && r) state.replies[id] = r;
  return r;
}
