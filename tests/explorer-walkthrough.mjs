// Drive the real page in headless Chrome over pinned fictional data.
// Run `node tests/explorer-walkthrough.mjs [screenshot-directory]`. Needs Node 22 and Chrome (or set CHROME).
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const shots = process.argv[2], SHIFT = 8;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const until = (child, stream, pattern) => new Promise((resolve, reject) => {
  let text = '';
  child.once('exit', () => reject(Error('process ended early')));
  child[stream].on('data', d => { const m = (text += d).match(pattern); if (m) resolve(m[0]); });
});

const cleanup = [];
async function demo() {
  const child = spawn('python3', ['-m', 'tests.explorer_demo'], {cwd: new URL('..', import.meta.url)});
  cleanup.push(() => child.kill('SIGINT'));
  return until(child, 'stdout', /http:\S+/);
}
async function browser({width = 1280, height = 800, reduced = false} = {}) {
  const profile = mkdtempSync(join(tmpdir(), 'nexus-walk-'));
  const child = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--no-first-run', '--user-data-dir=' + profile, 'about:blank']);
  cleanup.push(() => new Promise(r => { child.once('exit', () => { try { rmSync(profile, {recursive: true, force: true}); } catch {} r(); }); child.kill(); }));
  const {port} = new URL(await until(child, 'stderr', /ws:\/\/\S+/));
  const target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page');
  const socket = new WebSocket(target.webSocketDebuggerUrl), waiting = new Map(), errors = [];
  await new Promise(r => { socket.onopen = r; });
  let serial = 0;
  socket.onmessage = ({data}) => {
    const m = JSON.parse(data);
    if (m.id) { waiting.get(m.id)(m.result); waiting.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description);
  };
  const send = (method, params = {}) => new Promise(r => { waiting.set(++serial, r); socket.send(JSON.stringify({id: serial, method, params})); });
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false});
  if (reduced) await send('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});
  const page = {
    errors, send,
    async run(code) {
      const r = await send('Runtime.evaluate', {expression: code, awaitPromise: true, returnByValue: true});
      if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description);
      return r.result.value;
    },
    async settle() {
      // Ready once loading has ended and the camera has stopped moving the labels.
      for (let i = 0, last, same = 0; i < 200; i++) {
        await sleep(40);
        const now = await page.run(`document.querySelector('[aria-busy=true],#refresh[aria-disabled]') || !document.querySelector('h1') ? null
          : 'ready' + [...document.querySelectorAll('.node')].map(n => n.style.left + n.style.top)`);
        same = now && now === last ? same + 1 : 0;
        last = now;
        if (same === 4) return;
      }
      throw Error('page did not settle');
    },
    async click(selector, text = '') {
      const at = await page.run(`(() => { const e = [...document.querySelectorAll(${JSON.stringify(selector)})].find(e => e.textContent.includes(${JSON.stringify(text)}));
        if (!e) return null; e.scrollIntoView({block: 'nearest'}); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
      assert.ok(at, `missing ${selector} ${text}`);
      for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', {type, x: at[0], y: at[1], button: 'left', clickCount: 1});
      await page.settle();
    },
    async drag(dx, dy) {
      const at = {x: 300, y: 600};
      await send('Input.dispatchMouseEvent', {type: 'mousePressed', ...at, button: 'left', clickCount: 1});
      for (let i = 1; i <= 5; i++) await send('Input.dispatchMouseEvent', {type: 'mouseMoved', x: at.x + dx * i / 5, y: at.y + dy * i / 5, button: 'left', buttons: 1});
      await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x: at.x + dx, y: at.y + dy, button: 'left', clickCount: 1});
      await page.settle();
    },
    async key(key, modifiers = 0) {
      const windowsVirtualKeyCode = {Enter: 13, Tab: 9, Escape: 27, ArrowDown: 40}[key];
      await send('Input.dispatchKeyEvent', {type: 'keyDown', key, code: key, windowsVirtualKeyCode, modifiers, ...(key === 'Enter' && {text: '\r'})});
      await send('Input.dispatchKeyEvent', {type: 'keyUp', key, code: key, windowsVirtualKeyCode, modifiers});
    },
    async tabTo(text, modifiers = 0) {
      for (let i = 1; i < 90; i++) {
        await page.key('Tab', modifiers);
        if ((await page.run('document.activeElement.textContent')).includes(text)) return i;
      }
      throw Error('not reachable by keyboard: ' + text);
    },
    trail: () => page.run(`[...document.querySelectorAll('#trail button')].map(b => b.textContent).join(' > ')`),
    heading: () => page.run(`document.querySelector('h1').textContent`),
    text: () => page.run(`document.querySelector('#panel').innerText`),
    status: () => page.run(`document.querySelector('#status').textContent`),
    focus: () => page.run(`document.activeElement.textContent`),
    nodes: () => page.run(`Object.fromEntries([...document.querySelectorAll('.node')].map(n => [n.dataset.key, [Math.round(parseFloat(n.style.left)), Math.round(parseFloat(n.style.top))]]))`),
    async open(url) { await send('Page.navigate', {url}); await sleep(300); await page.settle(); },
    async shot(name) {
      if (shots) writeFileSync(join(shots, name + '.png'), Buffer.from((await send('Page.captureScreenshot')).data, 'base64'));
    },
  };
  return page;
}
const passed = text => console.log('ok - ' + text);

async function mouse() {
  const url = await demo(), page = await browser();
  await page.open(url);
  assert.equal(await page.heading(), '2 repositories');
  await page.shot('overview');
  await page.click('.node', 'checkout');
  assert.match(await page.text(), /#2 Round tax per line[\s\S]*#1 Fix cart rounding/);
  passed('select a repository in the scene and see recent PRs in order');

  await page.click('.item', '#2 Round tax');
  await page.drag(120, 40);
  await page.click('#plus');
  await page.click('.more');
  assert.equal(await page.run(`document.querySelectorAll('#panel .item').length`), 30);
  await page.click('.item', '#10 Tax differs');
  assert.match(await page.text(), /says it closes this issue[\s\S]*has not merged yet/);
  await page.click('#back');
  await page.click('.item', '#11 Cart total');
  assert.match(await page.text(), /say they close it\s*#1 Fix cart rounding merged check this[\s\S]*but the issue is open[\s\S]*mention it\s*#2 Round tax/i);
  await page.shot('issue');
  await page.click('#back');
  passed('issues show who says they close them, mentions stay separate and a contradiction is flagged');
  await page.click('.item', 'bbbbbbb');
  assert.match(await page.text(), /included in\s*#2/i);
  await page.click('#back');
  passed('open a commit and return to its PR');

  const before = await page.nodes();
  await page.click('.item', 'src/rounding.py');
  assert.match(await page.text(), /Also changed this file/);
  assert.equal(await page.run(`[...document.querySelectorAll('#panel [data-key]')].filter(b => b.dataset.key.includes('ledger')).length`), 0);
  await page.shot('file');
  await page.click('.item', '#1 Fix cart');
  assert.equal(await page.trail(), 'Repositories > checkout > #2 > rounding.py > #1');
  await page.click('#back');
  assert.equal(await page.heading(), 'src/rounding.py');
  await page.run('history.back()'); await page.settle();
  assert.match(await page.heading(), /^#2/);
  assert.match(await page.focus(), /src\/rounding.py/);
  assert.deepEqual(await page.nodes(), before);
  passed('follow the file to an older PR, then Back twice restores the panel, focus and camera');

  await page.click('.item', 'src/rounding.py');
  const placed = await page.run(`import('/model.js').then(m => [...document.querySelectorAll('.node')].map(n => [n.dataset.key, m.position(JSON.parse(n.dataset.key))]))`);
  await page.click('#refresh');
  assert.match(await page.status(), /1 item updated/);
  assert.equal(await page.trail(), 'Repositories > checkout > #2 > rounding.py');
  assert.equal(await page.run(`[...document.querySelectorAll('.item')].filter(b => b.textContent.includes('#3')).length`), 1);
  const after = new Map(await page.run(`import('/model.js').then(m => [...document.querySelectorAll('.node')].map(n => [n.dataset.key, m.position(JSON.parse(n.dataset.key))]))`));
  for (const [k, p] of placed) assert.deepEqual(after.get(k), p);
  assert.match(await page.text(), /<img src=x/);
  assert.notEqual(await page.run('document.title'), 'pwned');
  await page.shot('refreshed');
  passed('refresh adds one PR once, keeps the selection and positions, and shows hostile text literally');

  await page.click('.item', '#1 Fix cart');
  await page.click('#refresh');
  assert.match(await page.status(), /Nothing new. GitHub can take a minute|no longer available/);
  assert.equal(await page.heading(), 'src/rounding.py');
  assert.ok(!(await page.text()).includes('#1 Fix cart') && !(await page.trail()).includes('#1'));
  passed('a withdrawn PR leaves the panel, scene and trail');

  await page.click('#refresh');
  assert.match(await page.status(), /Stale: 1 of 2/);
  assert.match(await page.text(), /Stale\. GitHub’s request limit/);
  assert.match(await page.text(), /#2 Round tax/);
  await page.shot('stale');
  passed('a rate-limited refresh keeps the saved view and labels it stale');

  await page.click('#refresh');
  assert.equal(await page.trail(), 'Repositories');
  assert.ok(!(await page.run('document.body.innerText')).includes('checkout'));
  passed('lost access clears the repository from the page and trail');
  await page.run(`document.querySelector('#search').focus()`);
  await page.send('Input.insertText', {text: 'zzz-none'}); await sleep(300); await page.settle();
  assert.match(await page.text(), /0 results/);
  passed('search with no match has its own state');
  assert.deepEqual(page.errors, []);
}
async function keyboard() {
  const url = await demo(), keys = await browser({reduced: true});
  await keys.open(url);
  assert.equal(await keys.run(`document.querySelector('#motion').textContent`), 'Play');
  await keys.tabTo('List'); await keys.key('Enter'); await keys.settle();
  assert.equal(await keys.run(`getComputedStyle(document.querySelector('#world')).display`), 'none');
  await keys.tabTo('lumen/checkout'); await keys.key('Enter'); await keys.settle();
  await keys.tabTo('#2 Round tax'); await keys.key('Enter'); await keys.settle();
  await keys.tabTo('Show more'); await keys.key('Enter'); await keys.settle();
  await keys.tabTo('src/rounding.py'); await keys.key('Enter'); await keys.settle();
  await keys.tabTo('#1 Fix cart'); await keys.key('Enter'); await keys.settle();
  assert.equal(await keys.trail(), 'Repositories > checkout > #2 > rounding.py > #1');
  for (const expected of ['src/rounding.py', '#2 Round tax per line']) {
    await keys.tabTo('← Back', SHIFT); await keys.key('Enter'); await keys.settle();
    assert.equal(await keys.heading(), expected);
  }
  assert.match(await keys.focus(), /src\/rounding.py/);
  await keys.run(`document.querySelector('#search').focus()`);
  await keys.send('Input.insertText', {text: 'tax'}); await sleep(300); await keys.settle();
  assert.match(await keys.text(), /Pull request in lumen\/ledger[\s\S]*Pull request in lumen\/checkout/);
  await keys.tabTo('Round tax'); await keys.key('Enter'); await keys.settle();
  assert.equal(await keys.trail(), 'Repositories > checkout > #2 > ledger #2');
  await keys.shot('list');
  passed('the same journey works by keyboard in the list with reduced motion');
  assert.deepEqual(keys.errors, []);
}
async function narrow() {
  const url = await demo(), small = await browser({width: 390, height: 800});
  await small.open(url);
  await small.click('.item', 'lumen/checkout');
  assert.ok(await small.run('document.documentElement.scrollWidth <= innerWidth'));
  await small.shot('narrow');
  passed('a phone-width window has no sideways scroll');
}

// Each journey has its own server, database and browser, so they can run together.
const results = await Promise.allSettled([mouse(), keyboard(), narrow()]);
await Promise.all(cleanup.map(stop => stop()));
const failures = results.filter(r => r.status === 'rejected');
failures.forEach(f => console.error(f.reason));
process.exit(failures.length ? 1 : 0);
