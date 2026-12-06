/* shared/session-log.js - every Nova game page saves its own play log on the pod (2026-12-06, after Refael's Energy Dance
   play left NO log: "too many errors" and nothing to read back).

   The page's own log lines ({t, kind, detail}) are sent to the pod that served the page, in small batches DURING the play
   (every FLUSH_S) and once more at the end / when the tab is closed (navigator.sendBeacon), keyed by a session id.
   The pod (pod/rt_lk.py POST /slog/<sid>) appends them to <sessions dir>/<YYYY-MM-DD>/<game>-<sid>.jsonl on Nova's network
   volume (survives the pod) and rewrites <game>-<sid>.summary.json (screens reached, times, audio, fps, score, errors) so a
   play can be read in one look. tools/pod/nova_sessions.py <pod> pulls them; the launcher pulls them before any delete.

   Same page, no pod (GitHub Pages, a local file server): the first 404/405 turns the sender off - the game never waits for
   it and never shows an error for it (it is a log, not part of the game). ?slog=0 = off, ?slog=<url> = another endpoint.
   No picture, no sound and no microphone data is ever sent: only the lines the page already writes to its console.

   Usage:  import { sessionLog } from '../shared/session-log.js';
           const SL = sessionLog('energy');            // meta (screen, browser, url) is sent with the first batch
           SL.push({ t, kind, detail });               // from the page's own log() - nothing else to change
           SL.probe(() => ({ fps, audio... }));        // optional: a state line every PROBE_S seconds
           SL.end('result');                           // optional: the play ended (also sent on pagehide) */
const FLUSH_S = 3, PROBE_S = 5, MAX_BATCH = 200;   // [CLI-FILL] 3 s: a lost tab loses at most 3 s of lines; 200 lines < sendBeacon's 64 KB at ~250 B a line

function newSid(game){
  const d = new Date(), p = n => String(n).padStart(2, '0');
  const stamp = `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}-${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}`;
  return `${stamp}-${Math.random().toString(36).slice(2, 8)}`;
}

export function sessionLog(game, opt = {}){
  const Q = new URLSearchParams(location.search), q = Q.get('slog');
  const onHttp = /^https?:$/.test(location.protocol);
  const base = q && q !== '0' && q !== '1' ? q.replace(/\/$/, '') : '/slog';
  const S = { sid: opt.sid || newSid(game), game, on: q !== '0' && onHttp, seq: 0, sent: 0, failed: 0, queue: [], ended: false, probes: [], lastErr: '' };
  const url = () => `${base}/${S.sid}?game=${encodeURIComponent(game)}`;
  const meta = () => ({ game, sid: S.sid, url: location.pathname + location.search, started: new Date().toISOString(),
    screen: { w: innerWidth, h: innerHeight, dpr: devicePixelRatio || 1, sw: screen.width, sh: screen.height },
    ua: navigator.userAgent, lang: navigator.language, ref: document.referrer || '' });
  let metaSent = false;
  function body(final, events){ const b = { seq: S.seq++, final: !!final, events };
    if (!metaSent){ b.meta = meta(); metaSent = true; } return JSON.stringify(b); }
  async function flush(final = false){
    if (!S.on) return; if (S.busy){ if (final) S.wantFinal = true; return; } S.busy = true;
    try { await send(final); if (S.wantFinal){ S.wantFinal = false; await send(true); } } finally { S.busy = false; }
  }
  async function send(final){
    while (S.queue.length || final){
      const hadMeta = metaSent, ev = S.queue.splice(0, MAX_BATCH), txt = body(final && !S.queue.length, ev);
      try {
        const r = await fetch(url(), { method: 'POST', body: txt, keepalive: txt.length < 60000, headers: { 'Content-Type': 'text/plain' } });
        if (r.status === 404 || r.status === 405 || r.status === 501){ S.on = false; S.lastErr = 'no log endpoint (HTTP ' + r.status + ') - sender off'; console.log('[SLOG]', S.lastErr); return; }
        if (!r.ok) throw new Error('HTTP ' + r.status);
        S.sent += ev.length;
      } catch (e){ S.failed++; S.lastErr = String(e?.message || e); S.queue.unshift(...ev); S.seq--; metaSent = hadMeta; return; }
      if (final) break;
    }
  }
  function beacon(){
    if (!S.on || !navigator.sendBeacon) return;
    do { const ev = S.queue.splice(0, MAX_BATCH), txt = body(!S.queue.length, ev);
      if (!navigator.sendBeacon(url(), new Blob([txt], { type: 'text/plain' }))){ S.queue.unshift(...ev); break; } S.sent += ev.length; } while (S.queue.length);
  }
  const T0 = performance.now(), now = () => +((performance.now() - T0) / 1000).toFixed(2);
  const API = { S,
    get sid(){ return S.sid; },
    push(e){ if (!S.on) return; const x = { t: e.t ?? now(), kind: String(e.kind), detail: typeof e.detail === 'string' ? e.detail : JSON.stringify(e.detail ?? '') };
      S.queue.push(x); if (S.queue.length > 5000) S.queue.splice(0, S.queue.length - 5000); },
    probe(fn){ S.probes.push(fn); },
    end(why = 'end'){ if (S.ended) return; S.ended = true; API.push({ kind: 'session-end', detail: why }); flush(true); },
    flush };
  if (!S.on) return API;
  /* page errors are lines too (a play that "has many errors" must show them) */
  addEventListener('error', e => API.push({ kind: 'error', detail: `${e.message || e.type} @${(e.filename || '').split('/').pop()}:${e.lineno || ''}` }));
  addEventListener('unhandledrejection', e => API.push({ kind: 'error', detail: 'promise: ' + String(e.reason?.message || e.reason).slice(0, 300) }));
  addEventListener('resize', () => API.push({ kind: 'resize', detail: { w: innerWidth, h: innerHeight } }));
  API.push({ kind: 'session-start', detail: { sid: S.sid, game } });
  setInterval(() => { if (S.queue.length) flush(); }, FLUSH_S * 1000);
  setInterval(() => { for (const fn of S.probes){ try { API.push({ kind: 'state', detail: fn() }); } catch (e){ API.push({ kind: 'error', detail: 'probe: ' + e.message }); } } }, PROBE_S * 1000);
  /* the end of the tab: pagehide is the one event every browser fires (unload is unreliable on phones) */
  addEventListener('pagehide', () => { API.push({ kind: 'pagehide', detail: S.ended ? 'after end' : 'tab closed / left' }); beacon(); });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') beacon(); });
  return API;
}
