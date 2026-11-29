// Food stall (forecast lab) planner used in the ROE. Paste into the maze console after the bootstrap.
// fp2:     per item × slot linear rate model  sold/attendance ~ 1 + temp + rain + weekend + event + post-break
//          sold-out rows (sold >= prepared) are inflated when the notes say "we sold out a lot" (censoring);
//          `brk` = date a competitor opened ("a second food court opened on YYYY-MM-DD") → level shift dummy.
// capPlan: when the notes give "N prep minutes in each slot", fill each slot greedily with the unit that has the
//          highest expected profit per prep minute: price·P(D ≥ k) + leftover·P(D < k) − cost, D ~ N(mu, 0.3·mu).
// Results in the ROE: L1 84 %, L2 72 %, L3 88 %, L4 60 % (capacity), L5 76 %, L6 91 %, L7 66 %.
// Mastery for this lab is 16 marks: stop after ~L4 (later levels paid 10 %).
mz.fp2 = function (task, files, { inflate = 1.0, sd = 0.3, brk = null } = {}) {
  const parse = (s) => { const [h, ...L] = s.trim().split("\n"); const k = h.split(","); return L.map((l) => { const v = l.split(","); return Object.fromEntries(k.map((x, i) => [x, v[i] === "" || isNaN(v[i]) ? v[i] : +v[i]])); }); };
  const H = parse(files.history_csv), U = parse(files.upcoming_csv);
  const items = Object.fromEntries(task.items.map((i) => [i.item, i]));
  const X = (r) => [1, r.temp_c, r.rain_mm > 0 ? 1 : 0, ["Sat", "Sun"].includes(r.day) ? 1 : 0, r.event ? 1 : 0, brk && r.date >= brk ? 1 : 0];
  const p = 6;
  const ols = (rows, yf) => { const A = Array.from({ length: p }, () => Array(p).fill(0)), b = Array(p).fill(0);
    for (const r of rows) { const x = X(r), y = yf(r); for (let i = 0; i < p; i++) { b[i] += x[i] * y; for (let j = 0; j < p; j++) A[i][j] += x[i] * x[j]; } }
    for (let i = 0; i < p; i++) A[i][i] += 1e-2; // ridge: unseen events / no post-break rows stay finite
    for (let i = 0; i < p; i++) { let m = i; for (let k = i + 1; k < p; k++) if (Math.abs(A[k][i]) > Math.abs(A[m][i])) m = k; [A[i], A[m]] = [A[m], A[i]]; [b[i], b[m]] = [b[m], b[i]];
      for (let k = 0; k < p; k++) { if (k === i) continue; const f = A[k][i] / A[i][i]; for (let j = i; j < p; j++) A[k][j] -= f * A[i][j]; b[k] -= f * b[i]; } }
    return b.map((v, i) => v / A[i][i]); };
  const z = (q) => { const t = Math.sqrt(-2 * Math.log(q < 0.5 ? q : 1 - q)); const v = t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t * t * t); return q < 0.5 ? -v : v; };
  const M = {}; for (const it of Object.keys(items)) for (const sl of [...new Set(H.map((r) => r.slot))]) M[it + "|" + sl] = ols(H.filter((r) => r.item === it && r.slot === sl), (r) => (r.sold >= r.prepared ? r.sold * inflate : r.sold) / r.attendance);
  return U.map((r) => { const w = M[r.item + "|" + r.slot], I = items[r.item], price = r.price || I.price;
    const cr = Math.min(0.98, Math.max(0.02, (price - I.unit_cost) / (price - I.leftover_value)));
    const rate = Math.max(0, X(r).reduce((s, x, i) => s + x * w[i], 0)); const q = Math.round(rate * r.attendance * Math.exp(sd * z(cr)));
    return { date: r.date, slot: r.slot, item: r.item, quantity: Number.isFinite(q) ? Math.max(0, q) : 0 }; });
};
mz.capPlan = (T, files, opts) => {
  const I = Object.fromEntries(T.items.map((i) => [i.item, i])); const cap = T.capacity || 1e9;
  const U = files.upcoming_csv.trim().split("\n").slice(1).map((l) => l.split(","));
  const priceOf = {}; for (const r of U) priceOf[r[0] + "|" + r[2] + "|" + r[7]] = +r[8] || I[r[7]].price;
  const base = mz.fp2(T, files, { ...opts, sd: 0 }); // mean demand
  const Phi = (x) => { const t = 1 / (1 + 0.2316419 * Math.abs(x)); const d = 0.3989423 * Math.exp((-x * x) / 2); const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return x > 0 ? 1 - p : p; };
  const groups = {}; for (const p of base) (groups[p.date + "|" + p.slot] = groups[p.date + "|" + p.slot] || []).push({ ...p, mu: p.quantity, quantity: 0 });
  const plan = [];
  for (const g of Object.values(groups)) { let mins = cap;
    while (true) { let best = null, bv = 0;
      for (const p of g) { const it = I[p.item], pr0 = priceOf[p.date + "|" + p.slot + "|" + p.item] || it.price, k = p.quantity + 1, sd = Math.max(1, 0.3 * p.mu);
        const pr = 1 - Phi((k - 0.5 - p.mu) / sd), val = pr0 * pr + it.leftover_value * (1 - pr) - it.unit_cost, v = val / it.prep_minutes;
        if (val > 0 && it.prep_minutes <= mins && v > bv) { bv = v; best = p; } }
      if (!best) break; best.quantity++; mins -= I[best.item].prep_minutes; }
    for (const p of g) plan.push({ date: p.date, slot: p.slot, item: p.item, quantity: p.quantity }); }
  return plan;
};
// Usage (stand on a Food stall once so mz.labOpen gets the ticket; then from anywhere):
//   const t = await mz.lab("forecast", "task"); const notes = t.task.notes.join(" ");
//   const brk = notes.match(/On (\d{4}-\d\d-\d\d), a second food court/)?.[1] ?? null;
//   const inflate = /sold out a lot/.test(notes) ? 1.3 : 1.0;
//   const plan = t.task.capacity ? mz.capPlan(t.task, t.files, { inflate, brk }) : mz.fp2(t.task, t.files, { inflate, brk });
//   (await mz.lab("forecast", "check", { plan })).feedback.quality   // first check is free; pass mark is 0.5
//   await mz.lab("forecast", "submit", { plan });
