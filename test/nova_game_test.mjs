// NOVA GAME test (beta/nova-game.html on the voice-first core). No network to OpenAI: a FAKE voice service (?fake=1) is passed
// as `transport` to voiceFirst. Chrome's fake camera (--use-fake-device-for-media-stream) stands for the child: MoveNet sees
// NOBODY in it, so the walk takes the "nobody seen" side of every camera check (the flow and the laws, not the judging).
//   node test/nova_game_test.mjs            (static checks + the headless walk in voice, script and lips + quiet child + 5-min cap)
//   node test/nova_game_test.mjs --static   (static checks only)
import { readFileSync, existsSync } from 'node:fs';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = fileURLToPath(new URL('..', import.meta.url));
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const page = readFileSync(join(ROOT, 'beta/nova-game.html'), 'utf8');
const fnSrc = name => { const i = page.search(new RegExp('(async )?function ' + name + '\\(')); if (i < 0) return ''; let d = 0, j = page.indexOf('{', i); for (let k = j; k < page.length; k++){ if (page[k] === '{') d++; else if (page[k] === '}' && !--d) return page.slice(i, k + 1); } return ''; };

/* ── 1. STATIC: one mouth, no cancel, no second brain, no word lists ── */
console.log('1. STATIC (laws)');
const noFake = page.replace(fnSrc('fakeTransport'), '');
check(!/response\.cancel/.test(noFake), 'law 1: the page never sends response.cancel (only the fake service watches for it)');
check(!/response\.create/.test(noFake) && !/\.send\(/.test(noFake.replace(/fetch\([^)]*\)/g, '')), 'one mouth: the page never sends its own response.create - every line goes through vf.say / vf.ask');
check(!/new WebSocket|RTCPeerConnection|api\.openai\.com|chat\/completions/.test(noFake), 'one boss: no second voice or brain connection in the page');
const evSrc = fnSrc('ev');
check(evSrc && !/\.(includes|match|test|indexOf)\(/.test(evSrc) && !/kid-text[^;]*(go|picked|answered)\(/.test(evSrc), 'the page never judges the child\'s words (kid-text is only logged)');
check(/name: 'child_name'/.test(page) && /name: 'game_pick'/.test(page) && /name: 'play_other'/.test(page), 'the name, the pick and the yes/no come from her tools');
check(/\$\('pick'\)\.onclick/.test(page) && /\$\('other'\)\.onclick/.test(page), 'buttons are the backup for the pick and the yes/no');
check(/voiceNode: vf\.voiceNode/.test(page) && /fail\('LIPS'/.test(page) && /voice goes on/.test(page), 'law 3: the light mouth taps vf.voiceNode; a lips failure = red [LIPS] banner, the voice goes on');
check(!/runpod|pod\.|ditto|soulx/i.test(noFake.replace(/<!--[\s\S]*?-->/g, '').replace(/\/\*[\s\S]*?\*\//g, '').replace(/tools\/pod\/assets/g, '')), 'no GPU lips, no pod in the page');
const banned = ['great job', 'amazing', 'awesome', 'perfect'];
const said = [...page.matchAll(/vf\.(say|ask)\(\s*(['"`])([\s\S]*?)\2/g)].map(m => m[3].toLowerCase());
check(said.length > 5 && !said.some(s => banned.some(b => s.includes(b))), `no banned word in any line the page steers (${said.length} lines)`);
check(/NEVER say: great job, amazing, awesome, perfect/.test(page) && /NEVER greet twice/.test(page), 'the CORE persona carries the banned words and "never greet twice"');
const facts = [...page.matchAll(/fact\(\s*(['"`])([\s\S]*?)\1/g)].map(m => m[2].toLowerCase());
check(facts.every(f => !/\b(wrong|oops|bad|fail(ed)?|lost|loser)\b/.test(f.replace(/no "oops", no "wrong"/g, ''))), 'never negative: no negative word in the facts sent to her');
check(/fail\('SCRIPT', 'an asset is missing/.test(page) && /must\(ASSETS\.song\)/.test(page), 'a missing asset = red banner, the game refuses to start');
check(/\['voice', 'script', 'lips'\]/.test(page) && /log\('VOICE'/.test(page) && /log\('SCRIPT'/.test(page) && /log\('LIPS'/.test(page), 'modes voice|script|lips; log lines tagged by layer');
check(/transport: LIVE \? null : fakeTransport\(\)/.test(page) && /Q\.get\('fake'\) !== '1'/.test(page), 'the ?fake=1 hook passes a transport to voiceFirst');

/* ── 2. STATIC: the phase order ── */
console.log('\n2. STATIC (phase order)');
const order = (page.match(/const STEP_ORDER = \[([^\]]*)\]/) || [])[1]?.match(/'(\w+)'/g)?.map(s => s.slice(1, -1));
check(JSON.stringify(order) === JSON.stringify(['NAME', 'PICK', 'WARM', 'GAME', 'BREAK', 'OTHER', 'BYE']), 'STEP_ORDER = NAME PICK WARM GAME BREAK OTHER BYE');
const gos = s => [...s.matchAll(/go\(([^)]*)\)/g)].map(m => m[1]).join(' ');
const edges = { picked: /WARM_F[\s\S]*WARM_E|WARM_E[\s\S]*WARM_F/, warmEnergy: /GAME_E/, warmFreeze: /GAME_F/, gameEnergy: /BREAK/, gameFreeze: /BREAK/, danceBreak: /BYE[\s\S]*OTHER|OTHER[\s\S]*BYE/, answered: /WARM_F[\s\S]*BYE/ };
for (const [fn, re] of Object.entries(edges)) check(re.test(gos(fnSrc(fn))), `${fn}() moves on to ${re.source.replace(/\[\\s\\S\]\*/g, ' / ').replace(/\|.*/, '')}`);
check(/go\('PICK'\)/.test((page.match(/name: 'child_name'[\s\S]*?handler:[^\n]*/) || [''])[0]), 'child_name -> PICK');
for (const k of ['NAME', 'PICK', 'WARM_E', 'WARM_F', 'GAME_E', 'GAME_F', 'BREAK', 'OTHER', 'BYE']) check(new RegExp('\\n\\s*' + k + ':\\s+`PHASE').test(page) && /Exit|exit|stay silent|Stay quiet|stay quiet|let the game run|Otherwise stay silent/.test((page.match(new RegExp(k + ':\\s+`([\\s\\S]*?)`')) || ['', ''])[1]), `prompt state ${k} has a goal and an exit`);

if (process.argv.includes('--static')){ console.log(fail ? `\n${fail} FAILED` : '\nALL PASS (static)'); process.exit(fail ? 1 : 0); }

/* ── 3. THE WALK: headless Chrome, fake camera, fake voice service ── */
console.log('\n3. WALK (headless Chrome, fake camera, fake voice)');
const req = createRequire(import.meta.url); let chromium = null;
for (const p of ['/home/claude/.npm-global/lib/node_modules/playwright', 'playwright', 'playwright-core']) { try { ({ chromium } = req(p)); break; } catch {} }
check(!!chromium, 'playwright found (no silent skip)'); if (!chromium) process.exit(1);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.wasm': 'application/wasm' };
const srv = createServer((q, r) => { const u = decodeURIComponent(new URL(q.url, 'http://x').pathname); const f = normalize(join(ROOT, u));
  if (!f.startsWith(ROOT) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  const buf = readFileSync(f), range = q.headers.range;
  if (range) { const [a, b] = range.replace('bytes=', '').split('-'); const s = +a, e = b ? +b : buf.length - 1;
    r.writeHead(206, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream', 'Content-Range': `bytes ${s}-${e}/${buf.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - s + 1 }); return r.end(q.method === 'HEAD' ? undefined : buf.subarray(s, e + 1)); }
  r.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream', 'Accept-Ranges': 'bytes', 'Content-Length': buf.length }); r.end(q.method === 'HEAD' ? undefined : buf); });
await new Promise(ok => srv.listen(0, '127.0.0.1', ok)); const PORT = srv.address().port;
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1,localhost' } : undefined;   // the tracker code comes from cdn.jsdelivr.net
const br = await chromium.launch({ executablePath: existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined, headless: true, proxy,
  args: ['--no-sandbox', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });

async function walk(mode, extra = '', script = async () => {}){
  const ctx = await br.newContext({ permissions: ['camera', 'microphone'], viewport: { width: 1280, height: 720 } }); const pg = await ctx.newPage();
  const errs = []; pg.on('pageerror', e => errs.push(String(e.message || e)));
  await pg.goto(`http://127.0.0.1:${PORT}/beta/nova-game.html?mode=${mode}&fake=1&fast=1${extra}`);
  await pg.waitForFunction(() => window.novaState?.screen === 'ready' || document.getElementById('err').style.display === 'block', null, { timeout: 120000 });
  await pg.click('#go');
  const S = () => pg.evaluate(() => window.novaState);
  const until = (fn, ms, arg) => pg.waitForFunction(fn, arg, { timeout: ms, polling: 200 });
  const T = Date.now(); let ok = true;
  try { await script(pg, until); } catch (e) { ok = false; console.log('   walk stopped: ' + e.message.split('\n')[0]); }
  const st = await S(), log = await pg.evaluate(() => window.novaLog), banner = await pg.evaluate(() => document.getElementById('err').style.display === 'block' ? document.getElementById('err').textContent : null);
  await ctx.close();
  return { ok, st, log, banner, errs, s: Math.round((Date.now() - T) / 1000) };
}
const tool = (pg, name, args) => pg.evaluate(([n, a]) => window.novaFake.tool(n, a), [name, args]);
const refused = r => r.log.filter(l => /refused/.test(l.kind));
const tagged = r => r.log.every(l => ['VOICE', 'SCRIPT', 'LIPS'].includes(l.layer));
const lines = r => r.log.filter(l => l.kind === 'fake-sent' && l.detail === 'response.create').length;
function report(tag, r){ console.log(`   ${tag}: ${r.s} s, steps ${r.st.steps.join(' > ')}, ${lines(r)} lines of hers, ${r.st.facts.length} facts${r.banner ? ', banner: ' + r.banner : ''}${r.errs.length ? ', page errors: ' + r.errs.join(' | ') : ''}`); }

// voice: she greets, hears the name, chats - nothing else
{ const r = await walk('voice', '', async (pg, until) => {
    await until(() => window.novaState.step === 'NAME' && window.vf?.state.lines.length >= 1, 15000);
    await tool(pg, 'child_name', { name: 'Rafi' }); await until(() => window.vf.state.lines.length >= 2, 10000); });
  report('voice', r);
  check(r.ok && r.st.name === 'Rafi' && JSON.stringify(r.st.steps) === '["NAME"]', 'voice mode: greeting, the name through her tool, no phases');
  check(!refused(r).length && !r.banner && !r.errs.length, 'voice mode: nothing refused, no red banner, no page error');
  check(tagged(r), 'voice mode: every log line carries [VOICE]/[SCRIPT]/[LIPS]'); }

// script + lips: the whole flow, energy first, then the other one (freeze), then bye
const FULL = ['NAME', 'PICK', 'WARM_E', 'GAME_E', 'BREAK', 'OTHER', 'WARM_F', 'GAME_F', 'BREAK', 'BYE'];
async function fullFlow(pg, until){
  await until(() => window.novaState.step === 'NAME' && window.vf?.state.lines.length >= 1, 15000);
  await tool(pg, 'child_name', { name: 'Rafi' });
  await until(() => window.novaState.step === 'PICK', 5000); await tool(pg, 'game_pick', { game: 'energy' });
  await until(() => window.novaState.step === 'OTHER', 180000); await tool(pg, 'play_other', { answer: 'yes' });
  await until(() => window.novaState.ended, 180000);
}
for (const mode of ['script', 'lips']){
  const r = await walk(mode, '', fullFlow); report(mode, r);
  check(r.ok && JSON.stringify(r.st.steps) === JSON.stringify(FULL), `${mode}: steps in order ${FULL.join(' > ')}`);
  check(!refused(r).length, `${mode}: nothing refused (no cancel, never two lines at once)${refused(r).length ? ' - ' + JSON.stringify(refused(r)) : ''}`);
  check(!r.banner && !r.errs.length, `${mode}: no red banner, no page error`);
  check(r.log.some(l => l.kind === 'song-start') && r.log.some(l => l.kind === 'dance-end') && r.log.some(l => l.kind === 'freeze-end') && r.log.filter(l => l.kind === 'break-end').length === 2, `${mode}: the Energy song, the Freeze rounds and two dance breaks ran`);
  check(r.st.warm.energy?.bar === 'nobody' && r.st.warm.freeze?.tries.every(t => t === 'noshow'), `${mode}: the fake camera shows nobody - the warm-ups claim nothing (bar ${r.st.warm.energy?.bar}, statue ${r.st.warm.freeze?.tries.join('/')})`);
  check(!r.st.facts.some(f => /caught the child|held the statue|gold statue/.test(f)), `${mode}: truth-gate - no success fact without a camera result`);
  check(tagged(r), `${mode}: every log line carries its layer`);
  if (mode === 'lips') check(r.log.some(l => l.layer === 'LIPS' && l.kind === 'light mouth on'), 'lips: the light mouth is on (a sink on vf.voiceNode)'); }

// the quiet child: no name, no pick, no answer (quiet = 3 s for the test, 20 s live) -> one line each, and on
{ const r = await walk('script', '&quiet=3000', async (pg, until) => { await until(() => window.novaState.step === 'OTHER', 200000); await until(() => window.novaState.ended, 30000); });
  report('quiet', r); const q = r.log.filter(l => l.kind === 'quiet').map(l => l.detail);
  check(r.ok && JSON.stringify(q) === '["NAME","PICK","OTHER"]' && JSON.stringify(r.st.steps) === '["NAME","PICK","WARM_F","GAME_F","BREAK","OTHER","BYE"]', `quiet child: one line at NAME, PICK, OTHER and the flow moves on (${q.join(', ')})`);
  check(!refused(r).length && !r.errs.length, 'quiet child: nothing refused'); }

// the hard cap (5 min live; 20 s for the test): the game stops, bye
{ const r = await walk('script', '&cap=20', async (pg, until) => {
    await until(() => window.novaState.step === 'NAME' && window.vf?.state.lines.length >= 1, 15000); await tool(pg, 'child_name', { name: 'Rafi' });
    await until(() => window.novaState.step === 'PICK', 5000); await tool(pg, 'game_pick', { game: 'freeze' });
    await until(() => window.novaState.ended, 60000); });
  report('cap', r);
  check(r.ok && r.st.capped && r.st.steps[r.st.steps.length - 1] === 'BYE' && r.log.some(l => l.kind === 'cap'), 'cap: at the cap the game stops and she says bye');
  check(!refused(r).length && !r.errs.length, 'cap: nothing refused'); }

await br.close(); srv.close();
console.log('\nNOTE: the real WebRTC call to OpenAI is not tested here - this machine blocks UDP; the voice is the fake service.');
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
