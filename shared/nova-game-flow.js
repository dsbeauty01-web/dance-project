/* NOVA GAME FLOW (2026-12-15) - the founder's game script on the VOICE-FIRST core (skill voice-first-avatar). Pure: no DOM.
   The page (beta/nova-game.html) gives it the voice (vf from shared/voice-first.js), the camera (shared/camera-checks.js) and the music;
   test/nova_game_flow_test.mjs gives it fakes. The order of the laws is the order of this file:
     1. VOICE = ONE BOSS: nothing here cancels or remakes her answer; every line goes through vf.say / vf.ask (one mouth, one queue).
     2. SCRIPT = PROMPT STATES: the phases below are swapped with vf.setStep; game events are FACTS (vf.fact); the name and the pick are
        learned by HER through tools (flow.tools) - this file never judges the child's words with a list. Buttons are the backup.
     3. LIPS: not here at all (a sink on vf.voiceNode, in the page).
   THE SCRIPT (Refael): hi + name -> "What do you feel like - Freeze, or more Energy?" ->
     Freeze: music plays, music stops, the camera judges a 3 s statue (camera-checks statue), N rounds.
     Energy: the gold GO-LOW bar (camera-checks goLow), the bar slides up on 'lower', "You got it" ONLY on a camera win, N rounds.
     -> a short dance break -> a warm goodbye that names ONE real thing the child did. 5 min hard cap. Idle nudge after 15 s of
     silence at a question (NAME / PICK), max 3, then goodbye.
   TRUTH GATE: a win line / win fact is sent only when the camera returned res === 'win'. 'pass' (or anything else) claims nothing.

     const flow = createNovaGame({ log, cam, music, ui, opts });
     voiceFirst({ ..., tools: flow.tools, onEvent: (k, d) => { flow.onEvent(k, d); ... } }) -> vf
     flow.attach(vf); await flow.run();      // resolves after the goodbye has played
     flow.button('pick', 'freeze')           // the backup buttons
     flow.S                                  // the state (tests, the log)
   cam may be a PROMISE of the camera: the pose model loads for ~10 s and must never hold back the voice or the script (nova-intro lesson
   2026-12-15); the game awaits it only when a camera check starts. A camera that failed = null = every check claims nothing. */

export const STEP_ORDER = ['NAME', 'PICK', 'FREEZE', 'ENERGY', 'BREAK', 'BYE'];
export const DEFAULTS = {
  capMs: 5 * 60 * 1000,     // the brief: 5 minute hard cap (counted from Play: the whole session, CLAUDE.md "5-min MAX")
  idleMs: 15000,            // the brief: idle nudge after 15 s of silence
  maxNudges: 3,             // the brief: max 3, then goodbye
  freezeRounds: 3,          // [CLI-FILL] three music-stops: enough to learn the game, fits the cap
  freezeDanceMs: [4000, 7000], // [CLI-FILL] the music plays 4-7 s (random) before it stops - a freeze must surprise
  statueHoldMs: 3000,       // the brief + camera-checks statue default: a 3 s statue
  statueMaxMs: 7000,        // [CLI-FILL] the music stays stopped up to 7 s: ~1-2 s to stop moving + the 3 s hold + slack
  energyRounds: 2,          // [CLI-FILL] two go-low bars (low-beat passes at 16 s, so two rounds fit the cap)
  breakMs: 20000,           // [CLI-FILL] "a short dance break": 20 s of free dance, no score
  echoWaitMs: 400,          // [CLI-FILL] after a tool call, let her echo start before the next phase is queued
};

export const CORE = `You are Nova, a warm magical big-sister dance friend for a child of 6-10. English only. Warm, playful, 1-2 short sentences,
specific not generic. NEVER say: great job, amazing, awesome, perfect. NEVER greet twice: you say "Hi, I'm Nova" exactly once. Say the
child's name as they said it. Only respond to clear audio; if unclear, ask again in a friendly way ("Say that again?"). Never read stage
notes aloud. Vary your words, never sound like a script. You can NOT see the child: never say what they look like or do ("I see you
standing", "you stretched") unless a stage note tells you exactly that. TRUTH: you only claim what a stage note says the camera saw - never
invent a move, a win or a result. Never a negative word about the child (no "oops", "wrong", "almost", "missed").`;

export const STEPS = {
  NAME: `PHASE NAME. Goal: learn the child's name. Say hi once ("Hi! I'm Nova! What's your name?"), then listen. When they tell you their
         name, call the tool child_name with it. Exit when the name is known.`,
  PICK: `PHASE PICK. Goal: the child picks a game. Say their name once with joy, then ask: "What do you feel like - Freeze, or more Energy?".
         When they pick, call the tool game_pick with "freeze" or "energy", then echo their pick in under 8 words. If what they say is not
         a game, ask again once and tell them they can tap a button. Exit when game_pick was called.`,
  FREEZE: `PHASE FREEZE (the statue game). Music plays and the child dances; when the music stops they freeze like a statue. Stay quiet while
         the music is stopped (they are holding still). Speak only when asked or when a stage note comes: then 4-8 words, only what the
         note says. If a note says the camera did not see a statue: never negative, one warm thing to try next time. Exit: the next phase.`,
  ENERGY: `PHASE ENERGY (the go-low bar). A gold bar shines on their camera; they go LOW, under it. Speak only when asked or when a stage note
         comes: then 4-8 words, only what the note says. Never say they made it unless a note says the camera saw it. Exit: the next phase.`,
  BREAK: `PHASE DANCE BREAK. Free dancing, no score, nothing to do right. One short happy line when asked, then stay quiet and let them dance.`,
  BYE:  `PHASE BYE. Say goodbye in two short sentences: name the ONE true thing from the latest stage note (nothing else, nothing invented),
         then "come back whenever - I'll be here". Then stay silent.`,
};

const END = Symbol('end');

export function createNovaGame({ log = () => {}, cam = null, music = null, ui = {}, mode = 'script', opts = {} } = {}) {
  const O = { ...DEFAULTS, ...opts };
  const U = { step() {}, pickButtons() {}, card() {}, clock() {}, ...ui };
  const music_ = music || { play() {}, pause() {}, stop() {} };
  const camNow = async () => { try { return await cam; } catch (_) { return null; } };
  const S = { mode, step: null, steps: [], name: null, pick: null, pickHow: null, nudges: 0, facts: [], wins: [], results: [],
    lastKidAt: 0, stepAt: 0, startAt: 0, over: null, ended: false, byeThing: null };
  let vf = null, ac = null; const now = () => performance.now();
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // the end of the game (cap or 3 nudges) - every await in run() races it
  let endNow; const endP = new Promise(r => { endNow = r; });
  function finish(why) { if (S.over) return; S.over = why; log('SCRIPT', 'end', why); try { ac && ac.abort(); } catch (_) {} try { music_.stop(); } catch (_) {} endNow(END); }
  const guard = async p => { const r = await Promise.race([p, endP]); if (r === END || S.over) throw END; return r; };

  function step(st) { S.step = st; S.steps.push(st); S.stepAt = now(); vf.setStep(CORE + '\n' + STEPS[st]); log('SCRIPT', 'step', st); U.step(st); U.pickButtons(st === 'PICK'); }
  function fact(text) { S.facts.push(text); log('SCRIPT', 'fact', text); vf.fact(text); }

  /* the child's voice moves the idle clock; she talking does too (silence = nobody talks) */
  function onEvent(kind) { if (kind === 'kid-start' || kind === 'kid-text' || kind === 'kid-stop' || kind === 'her-stop') S.lastKidAt = now(); }

  /* wait for a condition (the name, the pick) with the idle nudge: 15 s of silence -> one nudge line; the 4th silence = goodbye */
  async function waitFor(cond, what) {
    while (!cond()) {
      await guard(sleep(100));
      const st = vf.state, busy = st.speaking || st.kidTalking || st.queue || st.responding;
      if (busy) continue;
      if (now() - Math.max(S.lastKidAt, S.stepAt) < O.idleMs) continue;
      if (S.nudges >= O.maxNudges) { log('SCRIPT', 'idle', { what, nudges: S.nudges, then: 'goodbye' }); throw END; }
      S.nudges++; S.lastKidAt = now(); log('SCRIPT', 'nudge', { what, n: S.nudges });
      fact(`${Math.round(O.idleMs / 1000)} seconds of silence while waiting for the child's ${what}. Claim nothing.`);
      await guard(vf.ask(`One short playful nudge${S.name ? ' with their name' : ''}: "hey${S.name ? ' ' + S.name : ''}? still there?" - then ask again for their ${what}.`));
    }
  }

  const tools = [
    { name: 'child_name', description: 'The child told you their name. Call this once with the name as they said it.',
      parameters: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      handler: a => { if (S.name) return 'already noted: ' + S.name; S.name = String(a.name || '').trim().slice(0, 24) || null; log('SCRIPT', 'name', S.name); return 'noted: ' + S.name; } },
    { name: 'game_pick', description: 'The child picked a game: freeze or energy.',
      parameters: { type: 'object', properties: { game: { type: 'string', enum: ['freeze', 'energy'] } }, required: ['game'] },
      handler: a => { if (S.pick) return 'already noted: ' + S.pick; if (S.step !== 'PICK') return 'not now - ask their name first';
        S.pick = a.game === 'energy' ? 'energy' : 'freeze'; S.pickHow = 'voice'; log('SCRIPT', 'pick', { game: S.pick, how: 'voice' }); return 'noted: ' + S.pick; } },
  ];
  /* the backup buttons: the tap is a FACT for her, the page never speaks over her */
  function button(kind, value) {
    if (kind !== 'pick' || S.step !== 'PICK' || S.pick) return false;
    S.pick = value === 'energy' ? 'energy' : 'freeze'; S.pickHow = 'button'; log('SCRIPT', 'pick', { game: S.pick, how: 'button' });
    fact('The child tapped the ' + S.pick + ' button: they picked ' + S.pick + '.'); return true;
  }

  /* ---------- the games ---------- */
  async function freeze() {
    step('FREEZE');
    await guard(vf.ask('Begin PHASE FREEZE: one short line - "Dance when the music plays, and freeze like a statue when it stops!"'));
    for (let i = 1; i <= O.freezeRounds; i++) {
      const [a, b] = O.freezeDanceMs; const danceMs = Math.round(a + Math.random() * (b - a));
      music_.play(); U.card('DANCE!'); log('SCRIPT', 'music', { round: i, play: true, ms: danceMs });
      await guard(sleep(danceMs));
      music_.pause(); U.card('FREEZE!'); log('SCRIPT', 'music', { round: i, play: false });   // the music stop IS the cue; holds are mute
      const c = await guard(camNow());
      const r = c ? await guard(c.statue({ holdMs: O.statueHoldMs, maxMs: O.statueMaxMs, signal: ac.signal })) : { res: 'pass', why: 'no camera' };
      U.card(null); S.results.push({ game: 'freeze', round: i, res: r.res }); log('SCRIPT', 'statue-result', { round: i, ...r });
      if (r.res === 'win') {                                   // TRUTH GATE: only a camera win
        S.wins.push({ game: 'freeze', round: i }); fact(`Freeze ${i}: the camera saw the child hold a real statue for ${O.statueHoldMs / 1000} seconds.`);
        await guard(vf.ask('Cheer the statue they just held in 4-8 words with their name.'));
      } else {
        fact(`Freeze ${i}: the camera did not see a ${O.statueHoldMs / 1000}-second statue this time. Claim nothing about it.`);
        await guard(vf.ask(i < O.freezeRounds ? 'One warm line, never negative: next time freeze the second the music stops, hold like ice.' : 'One warm line, never negative, that the freeze part is over.'));
      }
    }
    music_.stop();
  }

  async function energy() {
    step('ENERGY');
    for (let i = 1; i <= O.energyRounds; i++) {
      await guard(vf.ask(i === 1 ? 'Begin PHASE ENERGY: one short line - a gold bar is on your screen, go LOW, under it!' : 'One short line: here comes another gold bar - go low!'));
      U.card('GO LOW!'); music_.play();
      const c = await guard(camNow());
      const r = c ? await guard(c.goLow({ signal: ac.signal, onLower: () => { log('SCRIPT', 'bar', { round: i, lower: true });
          fact('8 seconds passed and the child is not under the bar yet; the bar slid up a little (easier). Claim nothing.');
          vf.ask('One short cheer-on, 2-4 words, like "Lower, lower!" - claim nothing.'); } })) : { res: 'pass', why: 'no camera' };
      U.card(null); music_.pause(); S.results.push({ game: 'energy', round: i, res: r.res }); log('SCRIPT', 'bar-result', { round: i, res: r.res });
      if (r.res === 'win') {                                   // TRUTH GATE: "You got it" only on a camera win
        S.wins.push({ game: 'energy', round: i }); fact(`Bar ${i}: the camera saw the child go LOW, under the gold bar.`);
        await guard(vf.say('You got it' + (S.name ? ', ' + S.name : '') + '!'));
      } else {
        fact(`Bar ${i}: time is up for this bar; the camera did not see the child under it. Claim nothing about it.`);
        await guard(vf.ask("One warm line that claims nothing, like \"Woo! Let's keep moving!\""));
      }
    }
    music_.stop();
  }

  async function danceBreak() {
    step('BREAK'); music_.play(); U.card('DANCE BREAK!');
    await guard(vf.ask('Begin PHASE DANCE BREAK: one short happy line - a free dance break, just dance with me!'));
    await guard(sleep(O.breakMs)); music_.stop(); U.card(null); log('SCRIPT', 'break-end', { ms: O.breakMs });
  }

  /* the ONE real thing for the goodbye: a camera win first, then their real pick, else nothing claimed */
  function oneRealThing() {
    const w = S.wins[0];
    if (w && w.game === 'freeze') return 'the camera saw them hold a real statue in the Freeze game';
    if (w && w.game === 'energy') return 'the camera saw them go low, under the gold bar';
    if (S.pick) return 'they picked ' + (S.pick === 'freeze' ? 'Freeze' : 'Energy') + ' and danced with you';
    if (S.name) return 'they told you their name, ' + S.name;
    return 'they came to play with you today';
  }
  async function bye(why) {
    try { music_.stop(); } catch (_) {}
    if (vf.state.queue) await waitIdle(8000);
    step('BYE'); S.byeThing = oneRealThing();
    fact((why === 'cap' ? 'Time is up for today (5 minutes). ' : why === 'idle' ? 'The child has been quiet for a while. ' : '') + 'The one true thing to name in the goodbye: ' + S.byeThing + '.');
    await vf.ask('Begin PHASE BYE now.');
    S.ended = true; log('SCRIPT', 'bye', { name: S.name, pick: S.pick, wins: S.wins.length, thing: S.byeThing, why });
    U.step('ENDED');
  }
  async function waitIdle(ms) { const t = now(); while (now() - t < ms && (vf.state.queue || vf.state.speaking || vf.state.responding)) await sleep(100); }

  async function run() {
    if (!vf) throw new Error('attach(vf) first');
    S.startAt = now(); S.lastKidAt = now(); ac = new AbortController();
    const capT = setTimeout(() => finish('cap'), O.capMs);
    const clk = setInterval(() => U.clock(Math.max(0, O.capMs - (now() - S.startAt))), 1000);
    let why = 'done';
    try {
      step('NAME'); vf.ask('Begin PHASE NAME now.');
      await waitFor(() => S.name, 'name');
      step('PICK'); vf.ask('Begin PHASE PICK now.');
      await waitFor(() => S.pick, 'pick');
      await guard(sleep(O.echoWaitMs));
      if (S.pick === 'freeze') await freeze(); else await energy();
      await danceBreak();
    } catch (e) { if (e !== END) { log('SCRIPT', 'refused', 'flow error: ' + (e && e.message || e)); why = 'error'; } else why = S.over || 'idle'; }
    clearTimeout(capT); clearInterval(clk); try { ac.abort(); } catch (_) {}
    await bye(why);
    return S;
  }

  return { S, tools, onEvent, button, run, attach(v) { vf = v; }, finish, oneRealThing };
}
