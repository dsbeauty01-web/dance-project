/* LIVE LOG (2026-12-15, Refael: "allow the live log to come to you, and the text on screen live"). For every test page.
   1. ON SCREEN: a panel (bottom-left) shows each line as it happens - her words, the child's words, steps, errors - with its layer tag.
   2. TO CLAUDE: every 2 s the new lines go to the key server (novapython /v2/log, room = the session id shown on screen);
      Claude reads them with GET /v2/log/recent and /v2/log/<room>. Nothing secret is sent (no keys, no audio).
   import { liveLog } from '../shared/live-log.js';  const L = liveLog({ api, page: 'nova-intro' });  L.add('VOICE', 'her', 'Hi!');
   ?log=0 hides the panel (lines are still sent). */
export function liveLog({ api = 'https://novapython.onrender.com', page = 'page', show = true } = {}) {
  const Q = new URLSearchParams(location.search);
  const room = page + '-' + new Date().toISOString().slice(5, 19).replace(/[-:T]/g, '') + '-' + Math.random().toString(36).slice(2, 5);
  const t0 = performance.now(), pending = [], all = [];
  let box = null;
  if (show && Q.get('log') !== '0') {
    box = document.createElement('div');
    box.style.cssText = 'position:fixed;left:8px;bottom:8px;width:min(46vw,520px);max-height:38vh;overflow:auto;z-index:50;background:rgba(0,0,0,.72);color:#e8e8ff;font:12px/1.35 ui-monospace,Menlo,monospace;padding:6px 8px;border-radius:10px;pointer-events:auto';
    box.innerHTML = '<div style="color:#ffc83d;font-weight:700">LIVE LOG · ' + room + '</div>';
    box.id = 'livelog';
    /* phone (narrow screen): the log covered the child's camera box and the captions (mobile check 2026-12-16). It starts folded behind
       a small button; it keeps logging and sending to the server either way. */
    if (innerWidth < 700) { box.style.display = 'none'; const t = document.createElement('button'); t.id = 'logbtn'; t.textContent = '📜 log';
      t.style.cssText = 'position:fixed;left:8px;bottom:8px;z-index:51;font:600 12px/1 system-ui,sans-serif;padding:6px 10px;border:0;border-radius:999px;background:rgba(0,0,0,.6);color:#e8e8ff';
      t.onclick = () => { const on = box.style.display === 'none'; box.style.display = on ? 'block' : 'none'; box.style.bottom = '40px'; box.style.width = 'calc(100vw - 16px)'; };
      document.body.appendChild(t); }
    document.body.appendChild(box);
  }
  const COL = { VOICE: '#7fd4ff', SCRIPT: '#ffd27f', LIPS: '#c79bff', ERR: '#ff6b6b' };
  function add(layer, kind, detail) {
    const t = ((performance.now() - t0) / 1000).toFixed(1);
    const txt = typeof detail === 'string' ? detail : (detail == null ? '' : JSON.stringify(detail));
    const line = t + ' [' + layer + '] ' + kind + (txt ? ' ' + txt.slice(0, 300) : '');
    pending.push(line); all.push(line);
    if (box) { const d = document.createElement('div'); d.textContent = line;
      d.style.color = kind === 'refused' || kind === 'error' ? COL.ERR : (kind === 'her' ? '#9effa0' : kind === 'you' ? '#ffffff' : (COL[layer] || '#ddd'));
      if (kind === 'her' || kind === 'you') d.style.fontWeight = '700';
      box.appendChild(d); box.scrollTop = box.scrollHeight; }
    return line;
  }
  async function flush() {
    if (!pending.length) return;
    const lines = pending.splice(0, pending.length);
    try { await fetch(api + '/v2/log', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ room, lines }) }); }
    catch (_) { pending.unshift(...lines); }
  }
  setInterval(flush, 2000);
  addEventListener('pagehide', () => { try { navigator.sendBeacon && pending.length && fetch(api + '/v2/log', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ room, lines: pending }) }); } catch (_) {} });
  addEventListener('error', e => add('ERR', 'error', 'page: ' + (e.message || e)));
  addEventListener('unhandledrejection', e => add('ERR', 'error', 'promise: ' + ((e.reason && e.reason.message) || e.reason)));
  add('VOICE', 'session', { room, ua: navigator.userAgent.slice(0, 80) });
  return { room, add, all };
}
