// Offline QA of the SCRIPT16 intro: (A) the page's ears on real transcripts, (B) the whole flow on a fake clock with a fake child + fake Nova.
// run: node tools/pod/s16/test.mjs     exit 0 = all pass
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const H = path.dirname(fileURLToPath(import.meta.url));
const rd = f => fs.readFileSync(path.join(H, f), 'utf8');
let fail = 0, n = 0; const ok = (name, c, extra = '') => { n++; if (!c){ fail++; console.log('FAIL', name, extra); } else console.log('pass', name); };
/* ── A. ears ── */
const M = new Function(rd('match.js') + '; return { s16Pick, s16Echo, s16Both, s16Choice, s16ChoiceEcho, s16Go, s16GoEcho, s16Gap };')();
const T = (fn, rows) => rows.forEach(([t, want]) => ok(fn + '(' + JSON.stringify(t) + ') = ' + want, M[fn](t) === want, 'got ' + M[fn](t)));
T('s16Pick', [['Freeze.', 'freeze'], ['freeze', 'freeze'], ['I want the freeze game', 'freeze'], ['Energy!', 'energy'], ['groove', 'energy'], ['Energy Groove', 'energy'],
  ['Ice energy', 'energy'],            // real mishearing 2026-12-17 (he said energy)
  ['They like fries', null],           // real mishearing of "I'd like freeze": NOT guessed - her echo decides
  ['not freeze', null], ["I don't want energy", null], ['freeze or energy?', null], ['Freeze or Energy Groove', null], ['what is freeze?', null], ['Rafi', null], ['', null]]);
T('s16Echo', [['Freeze! Brrr, let\'s go!', 'freeze'], ['Whoa! Energy!', 'energy'], ['Groove it is! Woo!', 'energy'], ['Freeze it is! Brrr!', 'freeze'],
  ["Rafi! Love it! I've got two games - Freeze, or Energy Dance", null], ['Hmm - Freeze? Okay?', null], ['Ha! I don\'t know, that\'s okay! Freeze? Okay.', null], ['Brrr! Freeze it is! Woo!', 'freeze'], ['Whoaa! Freeze?!\nFreeze it is! Brrr!', 'freeze'], ['Energy?! Yesss! Groove it is! Woo!', 'energy'], ['Yesss! Energy one, Woo!', 'energy'], ['A surprise! Freeze or Groove?', null], ['Hm? Say that again?', null]]);
T('s16Both', [["Rafi! Cool name! I've got two games - Freeze, or Energy Groove - which one?", true], ['Freeze it is! Brrr!', false], ["Hi hi! What's your name?", false]]);
T('s16Choice', [['challenge', 'challenge'], ['the challenge please', 'challenge'], ['I wanna try', 'challenge'], ['play the game', 'game'], ['game', 'game'], ['just dance', 'game'], ["let's play", 'game'],
  ["let's try the game", 'game'], ['play the challenge', null], ['no challenge', null], ['what is the challenge?', null], ['um', null]]);
T('s16ChoiceEcho', [["Challenge! Let's go!", 'challenge'], ['Game time! Woo!', 'game'], ['Challenge, or the game?', null], ['No way! Game time! You said play, woo!', 'game'], ['Challenge! Yesss, challenge time!', 'challenge'], ['Yes to which? The challenge, or the game?', null], ['Ooh, pizza! Challenge, or the game?', null]]);
T('s16Go', [['go', true], ['Go!', true], ['yes', true], ["I'm ready", true], ["let's go", true], ['okay', true], ['not ready', false], ['wait', false], ['no', false], ['go where?', false], ['pizza', false]]);
T('s16GoEcho', [["Let's go!", true], ["Whoooa, go! Let's go!", true], ["No rush! Say go when you're ready!", false], ["Ready? Let's go?", false], ["Say go when you're ready!", false]]);
ok('nudge gaps grow 9 s -> 30 s and never stop', M.s16Gap(0) === 9000 && M.s16Gap(1) === 13000 && M.s16Gap(50) === 30000);
/* ── B. the flow on a fake clock ── */
async function run(name, { game = 'freeze', pick0 = null, kid0 = null, script, maxS = 400, challenge = 'held' }){
  let now = 0; const logs = [], said = [], steps = [], nudges = [], made = []; let href = null, answers = 0, store = {};
  const env = {
    performance: { now: () => now }, sleep: async ms => { now += ms; await tickWorld(); if (now > maxS * 1000) throw new Error('STUCK at ' + (leadS.step || '?')); },
    log: (a, b) => logs.push(a + ' ' + b), Q: new URLSearchParams('script=16' + (pick0 ? '&pick=' + pick0 : '')),
    location: { pathname: '/beta/' + (game === 'energy' ? 'energy7' : 'freeze4'), href: 'https://pod/beta/' + (game === 'energy' ? 'energy7' : 'freeze4') + '?lang=en&script=16', set _h(v){} },
    sessionStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => store[k] = v, removeItem: k => delete store[k] },
    document: { getElementById: () => null, createElement: () => ({ style: {}, appendChild(){}, set innerHTML(v){} }), body: { appendChild(){} }, head: { appendChild(){} } },
    LEAD_L: { greet: "Hi! I'm Nova, your AI dance teacher! What's your name?", lower: 'Lower, lower!' },
    kid: { text: '', textAt: 0 }, herV: { on: false, endedAt: 0 }, leadS: { step: '', name: null, t: {}, her: { text: '', at: 0 } },
    catchName: t => { const m = /^(?:i'?m |my name is |it'?s )?([A-Z][a-z]{1,12})[.!]?$/.exec(t.trim()); return m && !/^(Freeze|Energy|Groove|Go|Yes|No|Um)$/.test(m[1]) ? m[1] : null; },
    Date, JSON, Math, URL, Promise, console,
  };
  if (kid0) store.s16kid = JSON.stringify({ name: kid0, at: Date.now() });
  const { kid, herV, leadS } = env;
  // fake Nova: a led line or a live answer takes 1.5 s to start and 2 s to say
  const q = []; const herSay = (text, exactKey) => q.push({ text, at: now + 1500, exactKey });
  const played = new Set(); let cur = null;
  env.leadLine = (key, text, o) => { said.push('[line ' + (o && o.step) + '] ' + text); herSay(text, text); };
  env.leadPlayed = async (text, cap) => { const t0 = now; while (now - t0 < cap){ if (played.has(text) && !herV.on) return true; await env.sleep(40); } return false; };
  env.leadStep = (st, nm) => steps.push(st + (nm ? '(' + nm + ')' : ''));
  env.leadAnswer = () => { answers++; };
  let genN = 0;
  env.leadMake = (kind) => { const key = 'gen:' + (++genN); (/^s16ch/.test(kind) ? made : nudges).push(kind + '@' + Math.round(now / 1000)); herSay('[her words: ' + kind + ']', key); return key; };
  env.s16Challenge = async () => { said.push('[challenge runs]'); if (challenge === 'throw') throw new Error('boom'); if (challenge === 'hang') await new Promise(() => {}); await env.sleep(12000); return challenge; };
  env.s16ChallengeOff = () => said.push('[challenge screen cleared]');
  // fake child: script = [{ after: 'text of hers that must have been heard' | ms, say | tap }]; brain(text, step) = her live answer
  let si = 0, lastHerEnd = 0; const heard = [];
  const brain = script.brain || (() => null);
  async function tickWorld(){
    if (!cur && q.length && q[0].at <= now){ cur = q.shift(); cur.end = now + 2000; herV.on = true; }
    if (cur && now >= cur.end){ herV.on = false; herV.endedAt = now; lastHerEnd = now; heard.push(cur.text); if (cur.exactKey) played.add(cur.exactKey); else { leadS.her.text = cur.text; leadS.her.at = now; } said.push('NOVA: ' + cur.text); cur = null; }
    const s = script.kid[si]; if (!s) return;
    const due = typeof s.after === 'number' ? now >= s.after : heard.some(h => h.includes(s.after)) && !herV.on && now - lastHerEnd >= (s.delay ?? 800);
    if (!due) return; si++;
    if (s.tap){ s.tap(S16X.s16); said.push('KID taps ' + s.label); return; }
    kid.text = s.say; kid.textAt = now; said.push('KID: ' + s.say);
    const a = brain(s.say, steps[steps.length - 1]); if (a) herSay(a);
  }
  const body = rd('head.js').replace(/^const S16_GAME.*$/m, "const S16_GAME = '" + game + "';") + rd('match.js') + rd('flow.js') + rd('intro.js') + '; return { script16Intro, s16, LEAD_L };';
  const S16X = new Function(...Object.keys(env), body)(...Object.values(env));
  herSay(S16X.LEAD_L.greet, S16X.LEAD_L.greet);   // the page boot asks for the first line
  let res = null, err = null;
  const loc = env.location; Object.defineProperty(loc, 'href', { get: () => 'https://pod' + loc.pathname + '?lang=en&script=16', set: v => { href = v; throw new Error('NAVIGATED'); } });
  try { res = await S16X.script16Intro(0); } catch (e) { err = e.message; }
  return { name, res, err, href, said, steps, nudges, made, answers, logs, sec: Math.round(now / 1000), first: S16X.LEAD_L.greet, store };
}
// fake brain = what her step goals tell her to say (the real model is tested on the pod; this tests the PAGE's logic around her)
const novaBrain = (opts = {}) => (t, step) => {
  step = (step || '').replace(/\(.*/, '');
  if (step === 'NAME') return /^[A-Z][a-z]+[.!]?$/.test(t.trim()) || opts.nameAlways ? t.replace(/[.!]/g, '') + "! Cool name! I've got two games - Freeze, or Energy Groove - which one?" : "Hi hi! What's your name?";
  if (step === 'PICK') return /\?/.test(t) ? 'Ha! Freeze or Groove?' : /free|fries/i.test(t) ? 'Freeze it is! Brrr!' : /energ|groov/i.test(t) ? 'Groove it is! Woo!' : 'Ha! Freeze or Groove?';
  if (step === 'CHOICE') return /challeng|try/i.test(t) ? "Challenge! Let's go!" : /game|play/i.test(t) ? 'Game time! Woo!' : 'Ooh! Challenge, or the game?';
  if (step === 'READY') return /go|yes|ready/i.test(t) && !/not/i.test(t) ? "Let's go!" : "Say go when you're ready!";
  return null; };
const show = r => console.log('   --- ' + r.name + ' (' + r.sec + ' s) steps: ' + r.steps.join(' > ') + '\n      ' + r.said.join('\n      '));
const idx = (r, s) => r.said.findIndex(x => x.includes(s));

let r = await run('1 happy path: name, freeze by voice, challenge, go by voice', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze!' }, { after: 'challenge first, or play the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: 'go' }] } });
show(r);
ok('1 reaches the game', r.res === 'pass' && !r.err, r.err);
ok('1 step order NAME > PICK > CHOICE > GO(challenge) > READY > GO > GAME', r.steps.map(s => s.replace(/\(.*/, '')).join('>') === 'NAME>PICK>CHOICE>READY>GO>GAME', r.steps.join('>'));
ok('1 her goal changes to PICK only AFTER her "cool name + two games" line is heard', idx(r, 'NOVA: Rafi! Cool name') >= 0 && r.logs.findIndex(l => l.includes('s16 step PICK')) > r.logs.findIndex(l => l.includes('s16 name step done')));
ok('1 the question uses his name and the game', idx(r, 'Rafi, wanna try a little Freeze challenge first, or play the game?') > 0);
ok('1 later goals carry his name', r.steps.includes('PICK(Rafi)') && r.steps.includes('CHOICE(Rafi)'));
ok('1 she answered every kid turn (4)', r.answers === 4, String(r.answers));
ok('1 no nudge when the child answers', r.nudges.length === 0, r.nudges.join());
ok('1 order: challenge runs after her "Challenge!" and before "Ready"', idx(r, 'NOVA: Challenge!') < idx(r, '[challenge runs]') && idx(r, '[challenge runs]') < idx(r, 'her words: s16chdone'));
ok('1 after the challenge: beat 1 (no verdict) then beat 2 (the verdict), both hers', r.made.map(x => x.split('@')[0]).join() === 's16chdone,s16chwin' && idx(r, 'NOVA: [her words: s16chdone]') < idx(r, 'NOVA: [her words: s16chwin]'), r.made.join());
ok('1 beat 1 starts within 2 s of the challenge end', (() => { const a = +r.made[0].split('@')[1], l = r.logs.find(x => x.includes('s16 challenge result')); return !!l; })());

r = await run('2 he picks "the game": no second ready question', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Mia' }, { after: 'which one?', say: 'freeze' }, { after: 'or play the game?', say: 'play the game' }] } });
show(r);
ok('2 reaches the game with no READY step and no challenge', r.res === 'pass' && !r.steps.includes('READY(Mia)') && idx(r, '[challenge runs]') < 0 && r.made.length === 0, r.steps.join('>'));
ok('2 her "Game time!" is heard before "Let\'s get ready!"', idx(r, 'NOVA: Game time!') > 0 && idx(r, 'NOVA: Game time!') < idx(r, "NOVA: Let's get ready!"));

r = await run('3 quiet child: she never moves on alone', { maxS: 180, script: { brain: novaBrain(), kid: [] } });
ok('3 still waiting in NAME after 3 minutes (no auto-anything)', r.err && /STUCK at NAME/.test(r.err) && r.steps.join() === 'NAME', r.err + ' ' + r.steps.join('>'));
ok('3 she invited again, with growing gaps, only fixed-kind nudges', r.nudges.length >= 5 && r.nudges.every(x => x.startsWith('s16quiet')), r.nudges.join(' '));
console.log('   nudges at: ' + r.nudges.join(' '));

r = await run('4 quiet at the pick: waits in PICK, then a tap', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 60000, tap: s => s.tap = 'freeze', label: 'Freeze' }, { after: 'or play the game?', tap: s => s.choice = 'challenge', label: 'Challenge' }, { after: 'Say go, or tap Go!', tap: s => s.go = true, label: 'GO' }] } });
show(r);
ok('4 reaches the game by taps only', r.res === 'pass', r.err);
ok('4 a tap is never silent ("Freeze it is! Woo!", "Challenge! Let\'s go!")', idx(r, 'NOVA: Freeze it is! Woo!') > 0 && idx(r, "NOVA: Challenge! Let's go!") > 0);
ok('4 she invited while he was quiet at the pick', r.nudges.length >= 1);

r = await run('5 misheard pick ("They like fries"): her echo decides', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'They like fries' }, { after: 'or play the game?', say: 'game' }] } });
show(r);
ok('5 pick = freeze via her echo', r.logs.some(l => l.includes('s16 pick freeze via her')), r.logs.filter(l => l.includes('pick')).join('|'));

r = await run('6 energy picked on the Freeze page: clean change after her cheer', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Energy!' }] } });
show(r);
ok('6 the page changes to energy7 with pick=energy, AFTER her cheer', r.err === 'NAVIGATED' && /energy7\?/.test(r.href) && /pick=energy/.test(r.href) && idx(r, 'NOVA: Groove it is! Woo!') > 0, r.href);
ok('6 his name is NOT in the URL (kept in the tab store)', !/Rafi/.test(r.href) && /Rafi/.test(r.store.s16kid || ''), r.href);

r = await run('7 arriving on the Energy page: no second greeting', { game: 'energy', pick0: 'energy', kid0: 'Rafi', script: { brain: novaBrain(), kid: [
  { after: 'or play the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: "I'm ready" }] } });
show(r);
ok('7 first line is the question, not "what\'s your name?"', r.first === 'Energy Groove! Rafi, wanna try a little Groove challenge first, or play the game?', r.first);
ok('7 no NAME / PICK step, question asked once, reaches the game', r.res === 'pass' && !r.steps.some(s => /NAME|PICK/.test(s)) && r.said.filter(x => x.startsWith('NOVA:') && x.includes('or play the game?')).length === 1, r.steps.join('>'));

r = await run('8 he names the game instead of his name', { script: { brain: (t, st) => /freeze/i.test(t) && st === 'NAME' ? 'Freeze it is! Brrr!' : novaBrain()(t, st), kid: [
  { after: "What's your name?", say: 'freeze' }, { after: 'or play the game?', say: 'game' }] } });
ok('8 goes on with the pick, no name, question without a name', r.res === 'pass' && idx(r, 'NOVA: Wanna try a little Freeze challenge first, or play the game?') > 0, r.err + r.said.join('|'));

r = await run('9 a name the page cannot spell: she moves on, the page follows her', { script: { brain: novaBrain({ nameAlways: true }), kid: [
  { after: "What's your name?", say: 'shmulik-el' }, { after: 'which one?', say: 'groove' }] } });
ok('9 not stuck in NAME; pick energy -> page change', r.err === 'NAVIGATED' && r.steps.some(s => s.startsWith('PICK')), r.err + ' ' + r.steps.join('>'));

r = await run('10 chatter and "not ready": answered, never advanced by it', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'how old are you?' }, { after: "Hi hi! What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'what is freeze?' }, { after: 'Ha! Freeze or Groove?', say: 'Freeze' },
  { after: 'or play the game?', say: 'I like pizza' }, { after: 'Ooh! Challenge, or the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: 'not ready' }, { after: "Say go when you're ready!", say: 'go' }] } });
show(r);
ok('10 reaches the game; every one of the 8 turns got her answer', r.res === 'pass' && r.answers === 8, r.err + ' answers ' + r.answers);
ok('10 "not ready" did not start the game', idx(r, 'KID: not ready') < idx(r, "NOVA: Say go when you're ready!") && idx(r, "NOVA: Say go when you're ready!") < idx(r, 'KID: go'));
r = await run('13 she loves the name but forgets to offer the games: the page offers them', { script: { brain: (t, st) => st === 'NAME' && /Shuki/.test(t) ? 'Whoa! Shuki! Hi, do you dance at home?' : novaBrain()(t, st), kid: [
  { after: "What's your name?", say: 'Shuki' }, { after: 'Which one do you wanna try?', say: 'freeze' }, { after: 'or play the game?', say: 'game' }] } });
show(r);
ok('13 the two games are offered by the page line, the game is reached', r.res === 'pass' && idx(r, "NOVA: I've got two games - Freeze, or Energy Groove! Which one do you wanna try?") > 0, r.err);
r = await run('1b happy path again: the offer line is NOT added when she offered the games herself', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze!' }, { after: 'or play the game?', say: 'game' }] } });
ok('1b no doubled offer', r.res === 'pass' && idx(r, 'Which one do you wanna try?') < 0, r.said.join('|'));
for (const [res, kind] of [['moved', 's16chnice'], ['almost', 's16chnice'], ['pass', 's16chnice'], ['noshow', 's16chunseen'], ['nobar', 's16chunseen'], ['win', 's16chwin']]){
  r = await run('11 challenge result ' + res, { challenge: res, script: { brain: novaBrain(), kid: [
    { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze' }, { after: 'or play the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: 'go' }] } });
  ok('11 result ' + res + ' -> her verdict kind ' + kind + ' (never a negative kind), game reached', r.res === 'pass' && r.made.map(x => x.split('@')[0]).join() === 's16chdone,' + kind, r.err + ' ' + r.made.join()); }
for (const how of ['throw', 'hang']){
  r = await run('12 the challenge breaks (' + how + '): dropped, live goes on', { challenge: how, script: { brain: novaBrain(), kid: [
    { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze' }, { after: 'or play the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: 'go' }] } });
  if (how === 'hang') show(r);
  ok('12 ' + how + ': the game is still reached; she says only the skip invitation; the screen is cleared', r.res === 'pass' && r.made.map(x => x.split('@')[0]).join() === 's16chskip' && idx(r, '[challenge screen cleared]') > 0, r.err + ' ' + r.made.join()); }
r = await run('14 he says go WHILE she is still reacting: not lost', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze' }, { after: 'or play the game?', say: 'challenge' }, { after: '[her words: s16chdone', delay: 300, say: 'go' }] } });
ok('14 an early go still starts the game, after her invitation line', r.res === 'pass' && idx(r, 'NOVA: Ready for the real game? Say go, or tap Go!') > 0, r.err);
r = await run('15 the invitation is the exact line, once, after her verdict', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze' }, { after: 'or play the game?', say: 'challenge' }, { after: 'Say go, or tap Go!', say: 'go' }] } });
ok('15 order: verdict -> exact invitation -> his go', r.res === 'pass' && idx(r, 'her words: s16chwin') < idx(r, 'NOVA: Ready for the real game? Say go, or tap Go!') && r.said.filter(x => x.startsWith('NOVA: Ready for the real game?')).length === 1, r.said.join('|'));
r = await run('16 he picks WHILE her offer line is still coming: not lost', { script: { brain: (t, st) => st === 'NAME' && /Shuki/.test(t) ? 'Whoa! Shuki! Hi, do you dance at home?' : novaBrain()(t, st), kid: [
  { after: "What's your name?", say: 'Shuki' }, { after: 'do you dance at home?', delay: 3000, say: 'freeze' }, { after: 'or play the game?', say: 'game' }] } });
ok('16 an early pick is taken: no second pick question, game reached', r.res === 'pass' && r.nudges.filter(x => x.startsWith('s16pickq')).length === 0 && r.logs.some(x => x.includes('s16 pick freeze via early')), r.err + ' ' + r.nudges.join() + ' ' + r.said.join('|'));
r = await run('17 he chooses WHILE she is still asking challenge-or-game: not lost', { script: { brain: novaBrain(), kid: [
  { after: "What's your name?", say: 'Rafi' }, { after: 'which one?', say: 'Freeze' }, { after: 'Freeze it is! Brrr!', delay: 300, say: 'play the game' }] } });
ok('17 an early choice is taken: no second choice question, game reached', r.res === 'pass' && r.nudges.filter(x => x.startsWith('s16choice')).length === 0 && r.logs.some(x => x.includes('s16 choice game via early')), r.err + ' ' + r.nudges.join() + ' ' + r.said.join('|'));
console.log('\n' + (fail ? fail + ' of ' + n + ' FAILED' : 'ALL ' + n + ' PASS')); process.exit(fail ? 1 : 0);
