// STEP 0 (paste on the maze "Choose a maze" screen, BEFORE clicking Enter):
// records every WebSocket message from the very first one, so forensics has full evidence.
// The bootstrap's own recorder sees ws.__rec and does not double-record.
window.mz = window.mz || {}; mz.ws = mz.ws || [];
if (!window.__mzEarly) {
  window.__mzEarly = true;
  const d = Object.getOwnPropertyDescriptor(WebSocket.prototype, "onmessage");
  Object.defineProperty(WebSocket.prototype, "onmessage", {
    configurable: true,
    get() { return d.get.call(this); },
    set(fn) { this.__rec = true; d.set.call(this, (e) => { try { mz.ws.push([Date.now(), e.data]); } catch {} return fn.call(this, e); }); },
  });
}
