// shared/nova-session.js — NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md): which seat of a shared pod is this child's?
//
// One GPU pod can serve several children at once: each child has their own brain (its own port), their own LiveKit room
// and their own live face. A page that is opened with `?s=1..N` (a named seat) or `?s=auto` (the first free seat) asks
// the pod's `GET /sessions` (pod/rt_lk.py, NOVA_MULTI_N) and gets one of:
//   { ok: true, s, n }                     this page already sits on its seat: go on as always
//   { ok: true, redirect: <url> }          the seat lives on a sibling port of the same pod: the page moves there
//   { ok: false, why, detail }             'full' | 'busy' | 'missing' | 'down' | 'none' | 'route'  -> the red banner
// A page WITHOUT `?s=` never calls this: a one-child pod behaves exactly as before.
// NO SILENT FALLBACK (CLAUDE.md law 4): anything short of a free seat is said on the page; the page never guesses a seat.

/** the same pod, another port: RunPod's proxy host is <pod>-<port>.proxy.runpod.net; a plain host uses :port */
export function originFor(loc, fromPort, toPort) {
  const tag = '-' + fromPort + '.';
  if (loc.hostname.includes(tag)) return loc.protocol + '//' + loc.hostname.replace(tag, '-' + toPort + '.');
  if (String(loc.port) === String(fromPort)) return loc.protocol + '//' + loc.hostname + ':' + toPort;
  return null;
}

export async function pickSession(want, { base = location.origin + '/', loc = location, fetcher = fetch } = {}) {
  let info;
  try {
    const r = await fetcher(base + 'sessions', { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    info = await r.json();
  } catch (e) { return { ok: false, why: 'none', detail: 'this pod does not answer /sessions (' + (e?.message || e) + ') - it is not a shared pod, open the link without s=' }; }
  const list = Array.isArray(info.sessions) ? info.sessions : [], mine = list.find(x => x.s === info.me);
  const seats = list.map(x => x.s + ':' + x.state).join(' ');
  let target;
  if (want === 'auto') {
    target = (mine && mine.state === 'free') ? mine : list.find(x => x.state === 'free');
    if (!target) return list.some(x => x.state === 'busy') ? { ok: false, why: 'full', detail: 'every seat of this pod is taken or down (' + seats + ')' }
                                                           : { ok: false, why: 'down', detail: 'no seat of this pod is ready (' + seats + ')' };
  } else {
    const k = /^\d+$/.test(String(want)) ? parseInt(want, 10) : NaN;
    target = list.find(x => x.s === k);
    if (!target) return { ok: false, why: 'missing', detail: 'seat s=' + want + ' is not on this pod (it has ' + (info.n || 0) + ': ' + seats + ')' };
    if (target.state === 'busy') return { ok: false, why: 'busy', detail: 'seat ' + k + ' is taken (' + seats + ')' };
    if (target.state !== 'free') return { ok: false, why: 'down', detail: 'seat ' + k + ' is not ready: its brain or its face server does not answer (' + seats + ')' };
  }
  if (mine && target.s === mine.s) return { ok: true, s: target.s, n: info.n };
  const origin = mine ? originFor(loc, mine.port, target.port) : null;
  if (!origin) return { ok: false, why: 'route', detail: 'seat ' + target.s + ' is on port ' + target.port + ' and this address (' + loc.host + ') cannot be turned into it' };
  // the link is kept as it is (`s=auto` stays auto: if that seat is taken a moment later, the seat's own page picks again)
  return { ok: true, s: target.s, n: info.n, redirect: origin + loc.pathname + (loc.search || '') + (loc.hash || '') };
}

/* What the CHILD reads on the red banner - never a negative word (CLAUDE.md law 4). [CLI-FILL] wording: no spec has these
   lines; the Hebrew is the same two lines and has not been read by a Hebrew speaker yet. */
const WORDS = {
  en: { wait: ['Nova is dancing with other friends right now ✨', 'Your turn is coming - try again in a little bit!'],
        soon: ['Nova is still getting her dance room ready ✨', 'Ask a grown-up to check the link, then try again!'], retry: 'Try again', op: 'For the operator: ' },
  he: { wait: ['נובה רוקדת עכשיו עם חברים אחרים ✨', 'התור שלך מגיע - נסו שוב עוד רגע!'],
        soon: ['נובה עוד מכינה את חדר הריקודים שלה ✨', 'בקשו מאדם מבוגר לבדוק את הקישור, ואז נסו שוב!'], retry: 'לנסות שוב', op: 'למפעיל: ' },
};
export function sessionWords(lang, why) {
  const W = WORDS[lang === 'he' ? 'he' : 'en'];
  return { lines: (why === 'full' || why === 'busy') ? W.wait : W.soon, retry: W.retry, op: W.op };
}
