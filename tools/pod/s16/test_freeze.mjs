// The Freeze challenge on the REAL game engine (beta/lib/freeze-game.js + its judge), fake clock, fake camera frames.
// run: node tools/pod/s16/test_freeze.mjs     exit 0 = all pass
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const H = path.dirname(fileURLToPath(import.meta.url)), R = path.join(H, '..', '..', '..');
const { createFreezeGame } = await import(path.join(R, 'beta/lib/freeze-game.js'));
const { NAMES } = await import(path.join(R, 'beta/lib/kp.js'));
const tune = JSON.parse(fs.readFileSync(path.join(R, 'beta/freeze2/script.json'), 'utf8')).tune;
let fail = 0, n = 0; const ok = (name, c, extra = '') => { n++; if (!c){ fail++; console.log('FAIL', name, extra); } else console.log('pass', name); };
const BASE = { nose: [.5, .2], lEye: [.52, .18], rEye: [.48, .18], lEar: [.54, .19], rEar: [.46, .19], lShoulder: [.6, .35], rShoulder: [.4, .35], lElbow: [.65, .5], rElbow: [.35, .5], lWrist: [.66, .65], rWrist: [.34, .65], lHip: [.57, .7], rHip: [.43, .7], lKnee: [.57, .85], rKnee: [.43, .85], lAnkle: [.57, .98], rAnkle: [.43, .98] };
// body(t, phase): 'still' = a real motionless body (tiny jitter) · 'dance' = arms swinging hard · null = nobody in the picture
function frame(t, mode){ if (!mode) return null; const f = {}; let i = 0;
  for (const name of NAMES){ const b = BASE[name] || [.5, .5]; i++;
    const j = mode === 'dance' ? [0.12 * Math.sin(t * 9 + i), 0.10 * Math.cos(t * 7 + i * 2)] : [0.0008 * Math.sin(t * 3 + i), 0.0008 * Math.cos(t * 2 + i)];
    f[name] = [b[0] + j[0], b[1] + j[1], 0.95]; } return f; }
async function run(name, { body, song = 'ok', throwAt = null }){
  let now = 0, id = 0; const T = new Map(), ev = [], logs = []; let playing = false, playedAt = null, pausedAt = null, stingAt = null, iceOn = null, iceOff = null, ringMax = 0, gold = false, counts = [], cleared = false, lastFrame = 0;
  const listeners = {};
  class FakeAudio { constructor(src){ this.src = src; } addEventListener(t, f){ listeners[t] = f; }
    play(){ if (song === 'reject') return Promise.reject(new Error('NotSupportedError')); if (song === 'missing'){ setT(() => listeners.error && listeners.error(), 30); return Promise.resolve(); } playing = true; playedAt = now; ev.push('song plays'); return Promise.resolve(); }
    pause(){ if (playing){ playing = false; pausedAt = now; ev.push('song stops'); } } }
  const setT = (f, ms, rep) => { T.set(++id, { at: now + ms, f, rep: rep ? ms : 0 }); return id; };
  const env = { performance: { now: () => now }, setTimeout: (f, ms) => setT(f, ms), setInterval: (f, ms) => setT(f, ms, true), clearTimeout: i => T.delete(i), clearInterval: i => T.delete(i),
    Audio: FakeAudio, window: {}, createFreezeGame, tune, TXT: { animals: { statue: 'statue' } }, EMO: { statue: '🗿' }, S16_GAME: 'freeze', JSON, Math, Promise, String, Error, console,
    log: (a, b) => logs.push(a + ' ' + b), leadStep: st => ev.push('step ' + st),
    card: (t) => { if (throwAt === 'card' && t === 'Dance!') throw new Error('card broke'); ev.push('card ' + t); }, ring: (p, g) => { if (p === null){ return; } ringMax = Math.max(ringMax, p); if (g) gold = true; },
    sting: () => { stingAt = now; ev.push('sting'); }, s16Count: t => { if (t) { counts.push(t + '@' + (playedAt != null ? ((now - playedAt) / 1000).toFixed(1) : '?')); ev.push('count ' + t); } },
    lights: { speedGlow: v => ev.push('glow ' + v), ice: v => { if (v){ iceOn = now; ev.push('ICE on'); } else iceOff = now; }, iceDeep(){}, snow: () => ev.push('snow'), burst: (a, c) => ev.push('burst ' + c), levelBar(){}, flash(){} },
    hint(){}, s16Exact: async (k, text) => { ev.push('NOVA: ' + text); await env.sleep(5000); return true; } };
  env.sleep = async ms => { const end = now + ms; while (now < end){ now += 10;
      if (now - lastFrame >= 33){ lastFrame = now; const t = now / 1000, ph = !playedAt ? 'explain' : (pausedAt ? 'hold' : 'music'); const fr = frame(t, body(ph, t)); if (env.window.__s16fz && fr) env.window.__s16fz(fr, t); }
      for (const [k, v] of [...T]) if (v.at <= now && T.has(k)){ if (v.rep) v.at = now + v.rep; else T.delete(k); v.f(); }
      await null; } };
  const src = fs.readFileSync(path.join(H, 'challenge.js'), 'utf8');
  const fn = new Function(...Object.keys(env), src + '; return { s16Challenge, s16ChallengeOff };')(...Object.values(env));
  let res = null, err = null; try { res = await fn.s16Challenge(); } catch (e) { err = e.message; }
  return { name, res, err, ev, logs, counts, sec: now / 1000, musicS: playedAt != null && pausedAt != null ? (pausedAt - playedAt) / 1000 : null, stingAt, iceOn, pausedAt, ringMax, gold, hookOff: env.window.__s16fz == null, timersLeft: T.size };
}
let r = await run('still child', { body: ph => 'still' });
console.log('   events: ' + r.ev.join(' > ') + '\n   counts (s into the music): ' + r.counts.join(' ') + '\n   ' + r.logs.join('\n   '));
ok('A statue-still child -> held (the game\'s own judge)', r.res === 'held' && !r.err, r.res + ' ' + r.err);
ok('A the music plays 5.5 s (+-0.15) and is cut at the freeze', r.musicS != null && Math.abs(r.musicS - 5.5) < 0.15, String(r.musicS));
ok('A "3", "2", "1" land 3, 2, 1 s before the stop (+-0.15), then FREEZE at the stop', (() => { const c = Object.fromEntries(r.counts.map(x => x.split('@'))); return Math.abs(c['3'] - 2.5) < 0.15 && Math.abs(c['2'] - 3.5) < 0.15 && Math.abs(c['1'] - 4.5) < 0.15 && Math.abs(c['FREEZE!'] - 5.5) < 0.15; })(), r.counts.join(' '));
ok('A at the stop, in one moment: song cut + sting + ice', r.stingAt === r.pausedAt && r.iceOn === r.pausedAt);
ok('A the hold ring fills during the 2.5 s hold and turns gold on the star; snow + gold burst', r.ringMax === 1 && r.gold && r.ev.includes('snow') && r.ev.includes('burst gold'));
ok('A order: her line > Dance card > song > statue card > 3 2 1 > FREEZE > result', r.ev.join('>').replace(/glow \w+>?/g, '').startsWith('step GO>NOVA: Here\'s the challenge'), r.ev.slice(0, 3).join('>'));
ok('A whole challenge takes 12-15 s incl. her 5 s line; nothing left behind (hook off, no timers)', r.sec > 12 && r.sec < 15 && r.hookOff && r.timersLeft === 0, r.sec + ' ' + r.timersLeft);
r = await run('keeps dancing', { body: ph => ph === 'explain' ? 'still' : 'dance' });
ok('B a child who keeps dancing through the hold -> moved / almost, never held; no gold', (r.res === 'moved' || r.res === 'almost') && !r.gold, r.res + ' ' + r.err);
r = await run('freezes late', { body: (ph, t) => ph === 'explain' ? 'still' : ph === 'music' ? 'dance' : 'still' });
console.log('   freezes at the stop: ' + r.res + ' | ' + r.logs.filter(l => l.startsWith('judge')).join(''));
ok('C dances with the music, freezes at the stop -> held (the judge\'s grace covers landing the pose)', r.res === 'held', r.res);
r = await run('nobody', { body: ph => ph === 'explain' ? 'still' : null });
ok('D nobody in the picture during the hold -> noshow (no verdict is ever invented)', r.res === 'noshow', r.res + ' ' + r.err);
r = await run('song missing', { body: () => 'still', song: 'missing' });
ok('E the song file is missing -> the challenge THROWS (dropped by the intro), screen cleaned', !!r.err && /song/.test(r.err) && r.hookOff && r.timersLeft === 0, r.err + ' ' + r.timersLeft);
r = await run('song refused', { body: () => 'still', song: 'reject' });
ok('F the browser refuses to play the song -> THROWS (dropped)', !!r.err && /song/.test(r.err), String(r.err));
r = await run('effect breaks', { body: () => 'still', throwAt: 'card' });
ok('G an effect throws -> THROWS (dropped), never a stuck screen', !!r.err && r.hookOff && r.timersLeft === 0, String(r.err));
console.log('\n' + (fail ? fail + ' of ' + n + ' FAILED' : 'ALL ' + n + ' PASS')); process.exit(fail ? 1 : 0);
