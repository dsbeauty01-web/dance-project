// NOVA GAME page test (beta/nova-game.html): headless Chrome with Chrome's FAKE camera and the page's FAKE voice service (?fake=1).
// The fake camera shows no child, so every camera check returns 'pass' -> the walk proves the flow, the laws and the truth gate on
// the real page (the judging itself is tested in test/low_beat_test.mjs and shared/camera-checks.js).
// The key server is pointed at this test's own little server (?api=), so nothing goes to novapython or OpenAI.
// Real WebRTC voice cannot be tested here (UDP is blocked in this container) - the "no voice" walk proves the red banner instead.
//   node test/nova_game_test.mjs
import { readFileSync, existsSync } from 'node:fs';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = fileURLToPath(new URL('..', import.meta.url));
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const page = readFileSync(join(ROOT, 'beta/nova-game.html'), 'utf8');

/* 1. STATIC: the page itself never speaks over her */
console.log('1. STATIC (laws in the page)');
const noFake = page.replace(/function fakeTransport\(\)\{[\s\S]*?\n\}\n/, '').replace(/<!--[\s\S]*?-->/g, '').replace(/\/\*[\s\S]*?\*\//g, '');
check(noFake !== page, 'the fake transport is found (and cut out for the checks below)');
check(!/response\.cancel/.test(noFake), 'law 1: the page never sends response.cancel');
check(!/response\.create/.test(noFake), 'one mouth: the page never sends its own response.create');
check(!/RTCPeerConnection|new WebSocket|api\.openai\.com|chat\/completions/.test(noFake), 'one boss: no second voice or brain in the page');
check(!/kid-text[^\n]*(button|tool|pick)\(/.test(noFake), 'the page never judges the child\'s words (kid-text is only logged)');
check(/voiceNode: vf\.voiceNode/.test(page) && /fail\('LIPS'/.test(page) && /voice goes on/.test(page), 'law 3: lips tap vf.voiceNode; a lips failure = red [LIPS] banner, the voice goes on');
check(/\['voice', 'script', 'lips'\]/.test(page) && /liveLog\(/.test(page), 'three modes + the live log');

/* 2. THE WALKS */
console.log('\n2. WALKS (headless Chrome, fake camera, fake voice)');
const req = createRequire(import.meta.url); let chromium = null;
for (const p of ['playwright', '/opt/npm-tools/node_modules/playwright', 'playwright-core']) { try { ({ chromium } = req(p)); break; } catch {} }
check(!!chromium, 'playwright found (no silent skip)'); if (!chromium) process.exit(1);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.wasm': 'application/wasm', '.task': 'application/octet-stream' };
const srv = createServer((q, r) => { const u = decodeURIComponent(new URL(q.url, 'http://x').pathname); const f = normalize(join(ROOT, u));
  if (!f.startsWith(ROOT) || !existsSync(f) || u.startsWith('/v2/')) { r.writeHead(404); return r.end(); }
  const buf = readFileSync(f), range = q.headers.range;
  if (range) { const [a, b] = range.replace('bytes=', '').split('-'); const s = +a, e = b ? +b : buf.length - 1;
    r.writeHead(206, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream', 'Content-Range': `bytes ${s}-${e}/${buf.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - s + 1 }); return r.end(q.method === 'HEAD' ? undefined : buf.subarray(s, e + 1)); }
  r.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream', 'Accept-Ranges': 'bytes', 'Content-Length': buf.length }); r.end(q.method === 'HEAD' ? undefined : buf); });
await new Promise(ok => srv.listen(0, '127.0.0.1', ok)); const BASE = `http://127.0.0.1:${srv.address().port}`;
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1,localhost' } : undefined;   // the pose engine code comes from cdn.jsdelivr.net
const br = await chromium.launch({ executablePath: existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined, headless: true, proxy,
  args: ['--no-sandbox', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });

async function walk(q, script = async () => {}, shot = null){
  const ctx = await br.newContext({ permissions: ['camera', 'microphone'], viewport: { width: 1280, height: 720 } }); const pg = await ctx.newPage();
  const errs = []; pg.on('pageerror', e => errs.push(String(e.message || e)));
  await pg.goto(`${BASE}/beta/nova-game.html?api=${encodeURIComponent(BASE)}&${q}`);
  await pg.waitForFunction(() => window.novaPage?.screen === 'ready' || document.getElementById('err').style.display === 'block', null, { timeout: 60000 });
  await pg.click('#go');
  const until = (fn, ms, arg) => pg.waitForFunction(fn, arg, { timeout: ms, polling: 200 });
  const T = Date.now(); let ok = true;
  try { await script(pg, until); } catch (e) { ok = false; console.log('   walk stopped: ' + e.message.split('\n')[0]); }
  if (shot) await pg.screenshot({ path: shot });
  const st = await pg.evaluate(() => window.novaState && JSON.parse(JSON.stringify(window.novaState))), log = await pg.evaluate(() => window.novaLog),
    sent = await pg.evaluate(() => window.novaFake ? window.novaFake.T.sent.map(o => ({ type: o.type, text: o.response?.instructions || o.item?.content?.[0]?.text || '' })) : []),
    banner = await pg.evaluate(() => document.getElementById('err').style.display === 'block' ? document.getElementById('err').textContent : null);
  await ctx.close();
  return { ok, st, log, sent, banner, errs, s: Math.round((Date.now() - T) / 1000) };
}
const tool = (pg, name, args) => pg.evaluate(([n, a]) => window.novaFake.tool(n, a), [name, args]);
const refused = r => r.log.filter(l => /refused/.test(l.kind));
const tagged = r => r.log.every(l => ['VOICE', 'SCRIPT', 'LIPS', 'ERR'].includes(l.layer));
const lines = r => r.sent.filter(o => o.type === 'response.create').map(o => o.text);
const facts = r => r.sent.filter(o => o.type === 'conversation.item.create').map(o => o.text);
const report = (tag, r) => { if (refused(r).length) console.log('   refused: ' + JSON.stringify(refused(r)).slice(0, 600)); console.log(`   ${tag}: ${r.s} s, steps ${r.st ? r.st.steps.join(' > ') : '-'}, ${lines(r).length} lines, ${facts(r).length} facts${r.banner ? ', banner: ' + r.banner : ''}${r.errs.length ? ', page errors: ' + r.errs.join(' | ') : ''}`); };
const SHOTS = process.env.SHOTS || '';
async function play(pg, until, pick){
  await until(() => window.novaState?.step === 'NAME' && window.vf?.state.lines.length >= 1, 60000);
  await tool(pg, 'child_name', { name: 'Rafi' });
  await until(() => window.novaState.step === 'PICK', 5000); await pg.waitForTimeout(400);
  if (pick === 'button') await pg.click('#pick [data-g=energy]'); else await tool(pg, 'game_pick', { game: pick });
  if (SHOTS) { try { await until(() => document.getElementById('card').style.display === 'block' || window.novaState.ended, 30000); await pg.screenshot({ path: SHOTS + '/game-mid-' + pick + '.png' }); } catch (_) {} }
  await until(() => window.novaState.ended, 120000);
}

// a. voice only: greeting, no steps, no camera
{ const r = await walk('mode=voice&fake=1', async (pg, until) => { await until(() => window.vf?.state.lines.length >= 1, 15000); }, SHOTS && SHOTS + '/game-voice.png');
  report('voice', r);
  check(r.ok && r.st === null && lines(r).length === 1 && /Hi! I'm Nova/.test(lines(r)[0]), 'voice: one greeting, no game steps');
  check(!r.errs.length && !r.banner && !refused(r).length, 'voice: no page error, no banner, nothing refused');
  check(tagged(r), 'voice: every log line carries its layer'); }

// b. no voice (the key server says no): a red [VOICE] banner, never a silent fallback
{ const r = await walk('mode=script', async (pg, until) => { await until(() => window.novaPage.screen === 'no-voice', 60000); }, SHOTS && SHOTS + '/game-novoice.png');
  report('no-voice', r);
  check(r.ok && /\[VOICE\] her live voice is not connected/.test(r.banner || ''), 'no voice: red [VOICE] banner names the layer');
  check(!r.errs.length, 'no voice: no page error'); }

// c. script, Freeze path / d. lips, Energy path / e. script, Energy picked by the BUTTON
for (const [mode, pick] of [['script', 'freeze'], ['lips', 'energy'], ['script', 'button']]){
  const r = await walk(`mode=${mode}&fake=1&fast=1`, (pg, until) => play(pg, until, pick), SHOTS && SHOTS + `/game-${mode}-${pick}.png`);
  const g = pick === 'freeze' ? 'FREEZE' : 'ENERGY'; report(`${mode}/${pick}`, r);
  check(r.ok && JSON.stringify(r.st.steps) === JSON.stringify(['NAME', 'PICK', g, 'BREAK', 'BYE']), `${mode}/${pick}: NAME > PICK > ${g} > BREAK > BYE`);
  check(!r.errs.length && !r.banner && !refused(r).length, `${mode}/${pick}: no page error, no red banner, nothing refused`);
  check(r.st.results.length >= 2 && r.st.results.every(x => x.res === 'pass'), `${mode}/${pick}: the fake camera shows nobody - every camera check is a pass (${r.st.results.map(x => x.res).join('/')})`);
  check(r.st.wins.length === 0 && !lines(r).some(l => /You got it|Cheer the statue/.test(l)) && !facts(r).some(f => /saw the child (hold|go LOW)/.test(f)), `${mode}/${pick}: truth gate - no win line, no win fact`);
  check(/^they picked (Freeze|Energy) and danced with you$/.test(r.st.byeThing), `${mode}/${pick}: the goodbye names the real pick ("${r.st.byeThing}")`);
  check(r.log.some(l => l.kind === 'camera' && l.detail?.on), `${mode}/${pick}: the real camera path ran (Chrome's fake camera)`);
  check(tagged(r), `${mode}/${pick}: every log line carries its layer`);
  if (mode === 'lips') check(r.log.some(l => l.layer === 'LIPS' && l.kind === 'light mouth on'), 'lips: the light mouth is on (a sink on vf.voiceNode)');
  if (pick === 'button') check(r.st.pickHow === 'button' && facts(r).some(f => /tapped the energy button/.test(f)), 'button: the tap is a fact to her'); }

// f. the quiet child: 3 nudges, then goodbye
{ const r = await walk('mode=script&fake=1&fast=1', async (pg, until) => { await until(() => window.novaState?.ended, 60000); });
  report('quiet', r);
  check(r.ok && r.st.nudges === 3 && JSON.stringify(r.st.steps) === '["NAME","BYE"]', 'quiet: 3 nudges, then goodbye');
  check(!r.errs.length && !refused(r).length, 'quiet: no page error, nothing refused'); }

// g. the hard cap (here 6 s instead of 5 min): cut, music off, goodbye
{ const r = await walk('mode=script&fake=1&fast=1&cap=6', (pg, until) => play(pg, until, 'freeze'));
  report('cap', r);
  check(r.ok && r.st.over === 'cap' && r.st.steps.at(-1) === 'BYE' && !r.st.steps.includes('BREAK'), 'cap: the game is cut, goodbye');
  check(!r.errs.length && !refused(r).length, 'cap: no page error, nothing refused'); }

await br.close(); srv.close();
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
