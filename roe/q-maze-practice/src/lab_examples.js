// Lab helpers for the ROE maze. Paste after maze_bootstrap.js. Stand on the lab's spot once (mz.labOpen(id)),
// then everything below talks to the lab's JSON API from anywhere.

// ---------- Bug bounty: reference implementation -> boundary tests -> free check -> submit ----------
// 1) Read the spec:   const t = (await mz.lab("bugs", "task")).task; t.rules; t.inputs; t.examples; t.max_tests
// 2) Code the rules as ref(input). Work in integers (paise / tenths) to avoid float errors.
//    Example (electricity bill: slabs, fixed charge, minimum bill, % tax, round half up):
const billRef = ({ units: u, category: c }) => {
  const e = c === "domestic" ? 4 * Math.min(u, 100) + 5 * Math.max(0, Math.min(u, 300) - 100) + 9 * Math.max(0, u - 300) : 10 * u;
  let b = e + 50; if (b < 100) b = 100;           // fixed charge, minimum bill
  return Math.floor((b * 108 + 50) / 100);       // +8% tax, round half up (integers)
};
// 3) Confirm it reproduces every worked example before writing tests.
async function bugCheck(spot, ref, inputs) {
  const t = (await mz.lab(spot, "task")).task;
  const ex = t.examples.map((e) => [ref(e.input), e.expected]);
  if (ex.some(([a, b]) => a !== b)) throw new Error("reference disagrees with examples: " + JSON.stringify(ex));
  const tests = inputs.slice(0, t.max_tests).map((input) => ({ input, expected: ref(input) }));
  const r = await mz.lab(spot, "check", { tests });   // first check is free
  return { tests, message: r.feedback?.message ?? r.message, survivors: r.feedback?.survivors };
}
// Boundary inputs to choose: each threshold and ±1, min/max of every input, an amount ending in exactly .5 with
// an even integer part (catches round-half-even), every flag on/off, an ineligible combination (e.g. senior +
// commercial), an empty list, the reject condition and just below it.
// const { tests } = await bugCheck("bugs", billRef, [{units:0,category:"domestic"}, {units:100,category:"domestic"}, ...]);
// await mz.lab("bugs", "submit", { tests });

// ---------- Food stall: censored demand + newsvendor quantity ----------
function forecastPlan(task, files, { inflate = 1.3, sd = 0.3 } = {}) {
  const parse = (s) => { const [h, ...L] = s.trim().split("\n"); const k = h.split(",");
    return L.map((l) => { const v = l.split(","); return Object.fromEntries(k.map((x, i) => [x, v[i] === "" || isNaN(v[i]) ? v[i] : +v[i]])); }); };
  const H = parse(files.history_csv), U = parse(files.upcoming_csv);
  const items = Object.fromEntries(task.items.map((i) => [i.item, i]));
  const X = (r) => [1, r.temp_c, r.rain_mm > 0 ? 1 : 0, ["Sat", "Sun"].includes(r.day) ? 1 : 0];
  const p = 4;
  const ols = (rows, yf) => { const A = Array.from({ length: p }, () => Array(p).fill(0)), b = Array(p).fill(0);
    for (const r of rows) { const x = X(r), y = yf(r); for (let i = 0; i < p; i++) { b[i] += x[i] * y; for (let j = 0; j < p; j++) A[i][j] += x[i] * x[j]; } }
    for (let i = 0; i < p; i++) A[i][i] += 1e-3;
    for (let i = 0; i < p; i++) { let m = i; for (let k = i + 1; k < p; k++) if (Math.abs(A[k][i]) > Math.abs(A[m][i])) m = k;
      [A[i], A[m]] = [A[m], A[i]]; [b[i], b[m]] = [b[m], b[i]];
      for (let k = 0; k < p; k++) { if (k === i) continue; const f = A[k][i] / A[i][i]; for (let j = i; j < p; j++) A[k][j] -= f * A[i][j]; b[k] -= f * b[i]; } }
    return b.map((v, i) => v / A[i][i]); };
  const z = (q) => { const t = Math.sqrt(-2 * Math.log(q < 0.5 ? q : 1 - q));
    const v = t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t * t * t); return q < 0.5 ? -v : v; };
  const M = {};
  for (const it of Object.keys(items)) for (const sl of [...new Set(H.map((r) => r.slot))])
    M[it + "|" + sl] = ols(H.filter((r) => r.item === it && r.slot === sl), (r) => (r.sold >= r.prepared ? r.sold * inflate : r.sold) / r.attendance);
  return U.map((r) => { const w = M[r.item + "|" + r.slot], I = items[r.item], price = r.price || I.price;
    const cr = Math.min(0.98, Math.max(0.02, (price - I.unit_cost) / (price - I.leftover_value)));
    const rate = Math.max(0, X(r).reduce((s, x, i) => s + x * w[i], 0));
    const q = Math.round(rate * r.attendance * Math.exp(sd * z(cr)));
    return { date: r.date, slot: r.slot, item: r.item, quantity: Number.isFinite(q) ? Math.max(0, Math.min(100000, q)) : 0 }; });
}
// Usage: const r = await mz.lab("forecast", "task");
//        const plan = forecastPlan(r.task, r.files, { inflate: r.task.notes.join(" ").includes("sold out") ? 1.3 : 1 });
//        (await mz.lab("forecast", "check", { plan })).feedback   // lost-sales >> waste => raise inflate; reverse => lower
//        await mz.lab("forecast", "submit", { plan });
