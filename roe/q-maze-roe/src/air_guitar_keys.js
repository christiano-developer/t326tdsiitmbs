// Air Guitar (fun game, keyboard mode) driver: paste into the game tab's console BEFORE pressing Play.
// The page computes the chart from the seed the server returns (guitarChart(seed) in /realtime/fun/chart.js)
// and scores strikes on its own audio clock: songMs = (ctx.currentTime - t0)*1000 - outputLatency.
// So: capture the AudioContext, catch the start response, and fire D/F/J/K when the song clock reaches each note.
// Lessons from the ROE: (1) a setTimeout schedule ignoring outputLatency was early on every note → 0 points;
// (2) installing a second hook doubled every press (103 strikes with no note → streak 9). Install ONCE.
(async () => {
  if (window.__agInstalled) return console.warn("already installed; reload the page to reinstall");
  window.__agInstalled = true;
  const C = await import("/realtime/fun/chart.js");
  const resume0 = AudioContext.prototype.resume;
  AudioContext.prototype.resume = function () { window.__ctx = this; return resume0.apply(this, arguments); };
  const fetch0 = window.fetch;
  window.fetch = async (...a) => {
    const r = await fetch0(...a);
    try {
      const j = await r.clone().json();
      if (j && j.seed !== undefined && j.window_ms) {
        const ctx = window.__ctx, t0 = ctx.currentTime + 3.2; // the page uses the same +3.2 s lead-in
        const notes = [...C.guitarChart(j.seed).notes].sort((x, y) => x.t - y.t), KEYS = ["d", "f", "j", "k"];
        let i = 0; window.__ag = { n: notes.length, sent: 0 };
        const lat = () => (ctx.outputLatency || ctx.baseLatency || 0) * 1000;
        const mc = new MessageChannel();
        const tick = () => {
          const s = (ctx.currentTime - t0) * 1000 - lat();
          while (i < notes.length && s >= notes[i].t - 8) {
            window.dispatchEvent(new KeyboardEvent("keydown", { key: KEYS[notes[i].lane], bubbles: true, cancelable: true }));
            window.__ag.sent++; i++;
          }
          if (i < notes.length) { if (notes[i].t - s > 60) setTimeout(tick, 20); else mc.port2.postMessage(0); }
        };
        mc.port1.onmessage = tick; setTimeout(tick, 50);
      }
    } catch {}
    return r;
  };
  console.log("Air Guitar driver ready: choose Keyboard, keep this tab visible, press Play");
})();
