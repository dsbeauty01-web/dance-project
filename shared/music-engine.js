/* shared/music-engine.js — THE ONE MUSIC CLOCK for Nova's Freeze (plan docs/NOVA-FREEZE-COMMERCIAL-PLAN-2026-11-29.md §2,
   package A). Ported from the ear-approved engine on main (pod/pages/animal-freeze.html `Music`, FREEZE-STRUCTURAL-FIX
   2026-08-26/27) plus the ticks Refael approved by ear on 2026-11-29 (tools/render_freeze_ticks.py,
   nova-freeze-music-WITH-TICKS.mp3).

   WebAudio buffers on ONE AudioContext. At start() EVERY freeze is scheduled sample-accurately, the same math as the
   render (tools/render_freeze_ticks.py):
     · the melody plays at MUSIC_GAIN 0.6;
     · before every freeze except the trick the melody dips to x0.62 for 4 beats and five ticks play at -4, -3, -2, -1
       and -0.5 beats (1400, 1570, 1760, 1980, 2220 Hz), TICK_GAIN 0.9;
     · at the cut the melody strips to the grid-locked bare beat (kick + woodblock, BEAT_GAIN 0.85 - never silence) with
       3 ms anti-click edges, and the "FREEZE!" sting (freezegame/sting_freeze.mp3, STING_GAIN 0.95) fires AT the cut;
     · at hold-end the melody slams back.
   Music.t() (seconds of song) is the clock every visual and every game phase is read from (CLAUDE.md clock law).
   Pause = ctx.suspend(): the whole timeline freezes and resumes bit-exact.

   Pure parts (no WebAudio) are exported for Node tests: FREEZE_TIMELINE, BEAT, buildSchedule(), speakWindows().
   Node graph:  song -> gSong ┐
                beat -> gBeat ┴-> gBed -> destination        (the freeze automation lives on gSong / gBeat, never cancelled)
                ticks -> gTick -> destination   sting -> gSting -> destination */

export const BPM = 129.2;                       // tools/render_freeze_preview.py BPM, main animal-freeze.html BPM
export const BEAT = 60 / BPM;                   // 0.4644 s
export const BEAT_OFFSET = 0.151;               // beat-1 offset of the song, measured by the analyzer (main BEAT_OFFSET)
export const SONG = { url: 'freezegame/animal-freeze-song.mp3', lengthS: 132.36, endS: 97.779 };   // = songEndS(FREEZE_TIMELINE): final hold-end + OUTRO (was 131.6 with 11 freezes)
export const STING_URL = 'freezegame/sting_freeze.mp3';
export const GAIN = { music: 0.6, beat: 0.85, sting: 0.95, tick: 0.9, dip: 0.62, edgeS: 0.003 };  // render_freeze_ticks.py values
export const TICKS = [[-4, 1400], [-3, 1570], [-2, 1760], [-1, 1980], [-0.5, 2220]];         // beats before the cut, Hz
export const CARD_BEATS = 8;                    // plan §2: the animal card at T - 8 beats (3.72 s)
export const CUE_BEATS = 4;                     // plan §2: melody dips + tick 1 at T - 4 beats (1.86 s)

/* plan §2 table = main FREEZES (beat-snapped) = render_freeze_ticks.py FREEZES. `clip` = the animal.
   [CLI-FILL] the trick's animal is 'statue' (no card, no warning: "freeze just as you are"), as in beta freeze4's trick round.
   FREEZE_TIMELINE_11 = the full ear-approved table (kept for reference and the renders). */
export const FREEZE_TIMELINE_11 = [
  { at: 11.761, hold: 2.5, clip: 'star' },     { at: 23.835, hold: 2.5, clip: 'bear' },
  { at: 35.445, hold: 2.5, clip: 'flamingo' }, { at: 48.448, hold: 2.5, clip: 'frog' },
  { at: 60.987, hold: 2.5, clip: 'star' },     { at: 64.702, hold: 2.5, clip: 'statue', trick: true },
  { at: 77.705, hold: 2.5, clip: 'flamingo' }, { at: 89.779, hold: 2.5, clip: 'frog' },
  { at: 101.854, hold: 2.5, clip: 'star' },    { at: 113.464, hold: 2.5, clip: 'bear' },
  { at: 125.074, hold: 5.0, clip: 'star', final: true },
];
/* 2026-11-30 Refael after his play: 8 FREEZES, not 11. Re-picked from the SAME beat-snapped cut times (no new time is
   invented): #1-#7 are the table's #1-#7 (the trick stays #6, 1.2 s after #5), the long final freeze moves onto the table's
   #8 cut (89.779 s, 5.0 s hold, 'star' as the table's final). The song then ends at the final hold + OUTRO: the melody slams
   back at 94.779 s and fades out (OUTRO.s 3.0, fade 2.5 s [CLI-FILL]: long enough to hear the music return after the last
   freeze, short enough that the ending starts at once). The game is 98 s of song instead of 132. */
export const FREEZE_TIMELINE = [
  ...FREEZE_TIMELINE_11.slice(0, 7),
  { at: 89.779, hold: 5.0, clip: 'star', final: true },
];
export const OUTRO = { s: 3.0, fadeS: 2.5 };
export const songEndS = (timeline = FREEZE_TIMELINE) => { const f = timeline[timeline.length - 1]; return +(f.at + f.hold + OUTRO.s).toFixed(3); };

/* every timed thing of the song, in song seconds - the music engine and the game read the SAME list */
export function buildSchedule(timeline = FREEZE_TIMELINE){
  const cuts = [], ticks = [], dips = [], stings = [], cards = [], cues = [];
  timeline.forEach((f, i) => {
    cuts.push({ i, at: f.at, hold: f.hold, end: f.at + f.hold, trick: !!f.trick, final: !!f.final, clip: f.clip });
    stings.push({ i, t: f.at });
    if (f.trick) return;                                                // THE TRICK: no card, no dip, no ticks
    cards.push({ i, t: f.at - CARD_BEATS * BEAT });
    cues.push({ i, t: f.at - CUE_BEATS * BEAT });
    dips.push({ i, from: f.at - CUE_BEATS * BEAT, to: f.at });
    TICKS.forEach(([b, hz], n) => ticks.push({ i, n, t: f.at + b * BEAT, hz }));
  });
  return { cuts, ticks, dips, stings, cards, cues };
}

/* THE SPEAK WINDOWS (plan §2 last row): from hold-end + 0.3 s to the next card - 1.0 s (for the trick, whose card does not
   exist, the next cut - 1.0 s). After the final freeze there is none: the ending has the floor. */
export const SPEAK = { afterHoldS: 0.3, beforeCardS: 1.0 };
export function speakWindows(timeline = FREEZE_TIMELINE){
  const out = [];
  for (let i = 0; i < timeline.length - 1; i++){
    const f = timeline[i], n = timeline[i + 1];
    const from = f.at + f.hold + SPEAK.afterHoldS, to = (n.trick ? n.at : n.at - CARD_BEATS * BEAT) - SPEAK.beforeCardS;
    out.push({ after: i, from: +from.toFixed(3), to: +to.toFixed(3), lenS: +Math.max(0, to - from).toFixed(3) });
  }
  return out;
}

/* ── the synthesized sounds: the same formulas as tools/render_freeze_preview.py / render_freeze_ticks.py ── */
function rng(seed){ let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function gauss(r){ const u = Math.max(1e-12, r()), v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
export function tickSamples(hz, sr){                                    // tick(freq): body + octave + click, 70 ms
  const n = Math.round(0.07 * sr), out = new Float32Array(n), r = rng(1);
  for (let k = 0; k < n; k++){ const t = k / sr;
    const body = Math.sin(2 * Math.PI * hz * t) * Math.exp(-55 * t) + 0.5 * Math.sin(2 * Math.PI * hz * 2.01 * t) * Math.exp(-80 * t);
    const click = gauss(r) * Math.exp(-900 * t) * 0.35;
    out[k] = 0.75 * (body + click); }
  return out;
}
export function beatCycleSamples(sr){                                   // ONE beat: kick at 0, woodblock at the half-beat
  const n = Math.ceil(BEAT * sr) + 1, out = new Float32Array(n);
  let ph = 0; const kn = Math.round(0.16 * sr);
  for (let k = 0; k < kn && k < n; k++){ const t = k / sr; ph += 2 * Math.PI * (110 * Math.exp(-18 * t) + 45) / sr; out[k] += 0.9 * Math.sin(ph) * Math.exp(-18 * t); }
  const w0 = Math.floor(BEAT / 2 * sr), wn = Math.round(0.05 * sr);
  for (let k = 0; k < wn && w0 + k < n; k++){ const t = k / sr; out[w0 + k] += 0.5 * Math.sin(2 * Math.PI * 1500 * t) * Math.exp(-90 * t); }
  return out;
}
/* the ice crack (package B): a short synthesized crack, no new asset. [CLI-FILL] 90 ms band noise + a falling 2.6->0.9 kHz
   chirp; game-vfx-juice "impact" sound. */
export function crackSamples(sr){
  const n = Math.round(0.09 * sr), out = new Float32Array(n), r = rng(7); let ph = 0, lp = 0;
  for (let k = 0; k < n; k++){ const t = k / sr, f = 900 + 1700 * Math.exp(-40 * t); ph += 2 * Math.PI * f / sr;
    const nz = gauss(r); lp += 0.35 * (nz - lp);
    out[k] = (0.55 * (nz - lp) * Math.exp(-60 * t) + 0.35 * Math.sin(ph) * Math.exp(-45 * t)); }
  return out;
}

/* createMusic({ ctx?, base?, timeline?, log? })
   ctx: an AudioContext (live) or an OfflineAudioContext (tests); created on init() when absent (inside the Play tap).
   base: URL prefix to the repo root ('../' from beta/). Assets missing = ready().missing lists them (the page shows the
   red banner - no silent fallback). */
export function createMusic({ ctx = null, base = '../', timeline = FREEZE_TIMELINE, log = () => {}, crack = false } = {}){
  const M = {
    ctx, timeline, sched: buildSchedule(timeline), songBuf: null, stingBuf: null, beatBuf: null, tickBufs: {}, crackBuf: null,
    gSong: null, gBeat: null, gBed: null, gTick: null, gSting: null, gFx: null, t0: null, perf0: null, started: false, missing: [],
    srcs: [],
    init(){
      if (!this.ctx) this.ctx = new (globalThis.AudioContext || globalThis.webkitAudioContext)();
      const c = this.ctx;
      try { if (c.state === 'suspended' && c.resume) c.resume().catch(() => {}); } catch (_){}
      this.gBed = c.createGain(); this.gBed.gain.value = 1; this.gBed.connect(c.destination);
      this.gSong = c.createGain(); this.gSong.gain.value = GAIN.music; this.gSong.connect(this.gBed);
      this.gBeat = c.createGain(); this.gBeat.gain.value = 0; this.gBeat.connect(this.gBed);
      this.gTick = c.createGain(); this.gTick.gain.value = GAIN.tick; this.gTick.connect(c.destination);
      this.gSting = c.createGain(); this.gSting.gain.value = GAIN.sting; this.gSting.connect(c.destination);
      this.gFx = c.createGain(); this.gFx.gain.value = 1; this.gFx.connect(c.destination);
      this._ready = this._load();
      return this;
    },
    async _fetch(url){ const r = await fetch(url, { cache: 'force-cache' }); if (!r.ok) throw new Error(url + ' -> ' + r.status);
      return await this.ctx.decodeAudioData(await r.arrayBuffer()); },
    _buf(samples){ const b = this.ctx.createBuffer(1, samples.length, this.ctx.sampleRate); b.getChannelData(0).set(samples); return b; },
    async _load(){
      const sr = this.ctx.sampleRate;
      try { this.songBuf = await this._fetch(base + SONG.url); } catch (e){ this.missing.push('song ' + SONG.url + ' (' + (e.message || e) + ')'); }
      try { this.stingBuf = await this._fetch(base + STING_URL); } catch (e){ this.missing.push('sting ' + STING_URL + ' (' + (e.message || e) + ')'); }
      this.beatBuf = this._buf(beatCycleSamples(sr));
      for (const [, hz] of TICKS) this.tickBufs[hz] = this._buf(tickSamples(hz, sr));
      this.crackBuf = this._buf(crackSamples(sr));
      log('music', 'buffers ' + JSON.stringify({ song: !!this.songBuf, songS: this.songBuf ? +this.songBuf.duration.toFixed(2) : null, sting: !!this.stingBuf, sr, missing: this.missing }));
      return { ok: !this.missing.length, missing: this.missing };
    },
    ready(){ return this._ready; },
    /* start(lead): the song starts `lead` s from now (0.15 s live, as main; 0 offline). Every freeze is scheduled NOW. */
    start(lead = 0.15){
      if (this.started) return this.t0; this.started = true;
      const c = this.ctx, t0 = this.t0 = c.currentTime + lead, E = GAIN.edgeS;
      this.perf0 = (globalThis.performance ? performance.now() : 0) + lead * 1000;
      const play = (buf, bus, at, loop) => { if (!buf) return null; const s = c.createBufferSource(); s.buffer = buf;
        if (loop){ s.loop = true; s.loopStart = 0; s.loopEnd = BEAT; } s.connect(bus); s.start(at); this.srcs.push(s); return s; };
      play(this.songBuf, this.gSong, t0);
      play(this.beatBuf, this.gBeat, t0 + BEAT_OFFSET, true);
      const gs = this.gSong.gain, gb = this.gBeat.gain, MG = GAIN.music, BG = GAIN.beat;
      gs.setValueAtTime(MG, t0); gb.setValueAtTime(0, t0);
      const dipped = new Set(this.sched.dips.map(d => d.i));
      for (const d of this.sched.dips){ gs.setValueAtTime(MG, t0 + d.from); gs.setValueAtTime(MG * GAIN.dip, t0 + d.from + 1e-4); }
      for (const f of this.sched.cuts){
        const pre = dipped.has(f.i) ? MG * GAIN.dip : MG;
        gs.setValueAtTime(pre, t0 + f.at - E); gs.linearRampToValueAtTime(0, t0 + f.at);
        gb.setValueAtTime(0, t0 + f.at - E);   gb.linearRampToValueAtTime(BG, t0 + f.at);
        gs.setValueAtTime(0, t0 + f.end - E);  gs.linearRampToValueAtTime(MG, t0 + f.end);
        gb.setValueAtTime(BG, t0 + f.end - E); gb.linearRampToValueAtTime(0, t0 + f.end);
      }
      /* the outro (2026-11-30, 8 freezes): the melody fades out OUTRO.fadeS before the song end, then every source stops */
      const endS = songEndS(this.timeline);
      if (endS < SONG.lengthS){ gs.setValueAtTime(MG, t0 + endS - OUTRO.fadeS); gs.linearRampToValueAtTime(0, t0 + endS);
        for (const s of this.srcs) { try { s.stop(t0 + endS + 0.05); } catch (_){} } }
      for (const k of this.sched.ticks) play(this.tickBufs[k.hz], this.gTick, t0 + k.t);
      for (const s of this.sched.stings) play(this.stingBuf, this.gSting, t0 + s.t);
      if (crack) for (const f of this.sched.cuts) play(this.crackBuf, this.gFx, t0 + f.at);     // plan B: the ice crack ON the cut, sample-exact
      log('music', 'started ' + JSON.stringify({ t0: +t0.toFixed(3), cuts: this.sched.cuts.length, ticks: this.sched.ticks.length, stings: this.stingBuf ? this.sched.stings.length : 0 }));
      return t0;
    },
    /* a one-shot synthesized effect on the music clock (package B: the ice crack within 30 ms of the cut) */
    fx(kind, songT, gain = 0.8){ if (!this.started) return; const b = kind === 'crack' ? this.crackBuf : null; if (!b) return;
      const s = this.ctx.createBufferSource(), g = this.ctx.createGain(); s.buffer = b; g.gain.value = gain; s.connect(g); g.connect(this.gFx);
      s.start(Math.max(this.ctx.currentTime, this.t0 + songT)); },
    /* a ding on the music clock (package B: star ding whose pitch rises with the streak; almost = soft chime) */
    ding(hz, gain = 0.25, durS = 0.35, when = null){ if (!this.ctx) return; const c = this.ctx, t = when == null ? c.currentTime + 0.01 : when;
      const o = c.createOscillator(), g = c.createGain(); o.type = 'sine'; o.frequency.value = hz;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + 0.008); g.gain.exponentialRampToValueAtTime(0.0005, t + durS);
      o.connect(g); g.connect(this.gFx); o.start(t); o.stop(t + durS + 0.02); },
    /* her voice over the music in a speak window: the BED ducks (gBed only - the freeze automation on gSong/gBeat is sacred) */
    duck(v, ms = 150){ if (!this.gBed) return; const g = this.gBed.gain, now = this.ctx.currentTime;
      g.cancelScheduledValues(now); g.setValueAtTime(g.value, now); g.linearRampToValueAtTime(v, now + ms / 1000); },
    /* song seconds as HEARD: the context clock minus the output latency (what the speaker is playing now), so the card, the
       ticks' pulses and the judge's cut sit on the sound the child hears. Offline (tests) the latency is 0. */
    t(){ return this.t0 == null ? 0 : Math.max(0, this.ctx.currentTime - this.t0 - (this.ctx.outputLatency || 0)); },
    /* the clock against the page clock: what is HEARD now (output timestamp) vs performance.now() since the song began */
    clock(){
      if (this.t0 == null) return { t: 0, drift_ms: null };
      let heard = this.ctx.currentTime - this.t0, perfT = ((globalThis.performance ? performance.now() : 0) - this.perf0) / 1000;
      try { const o = this.ctx.getOutputTimestamp && this.ctx.getOutputTimestamp();
        if (o && o.contextTime > 0 && o.performanceTime > 0){ heard = o.contextTime - this.t0; perfT = (o.performanceTime - this.perf0) / 1000; } } catch (_){}
      return { t: +this.t().toFixed(3), ctxT: +(this.ctx.currentTime - this.t0).toFixed(3), heard: +heard.toFixed(3), drift_ms: Math.round((heard - perfT) * 1000), outLatency_ms: Math.round(((this.ctx.outputLatency || 0) + (this.ctx.baseLatency || 0)) * 1000) };
    },
    pause(){ try { return this.ctx.suspend(); } catch (_){ } },
    resume(){ try { return this.ctx.resume(); } catch (_){ } },
    stop(){ for (const s of this.srcs){ try { s.stop(); } catch (_){} } this.srcs = []; },
  };
  return M;
}
