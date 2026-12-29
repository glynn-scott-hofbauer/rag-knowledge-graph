import {ago, explain, glow, key, kindOf, labeled, position, repositoryOf, safeLink, shortLabel} from './model.js';

const $ = id => document.getElementById(id);
const world = $('world'), canvas = world.querySelector('canvas'), ctx = canvas.getContext('2d');
const panel = $('panel'), search = $('search');
const TONES = {repository: '#61ffde', pull_request: '#b198ff', issue: '#ff9e7a', path: '#7ec4ff', commit: '#fdc475'};
const NAMES = {repository: 'Repository', pull_request: 'Pull request', issue: 'Issue', path: 'Changed file', commit: 'Commit'};
const PAGE = 20;
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

// ---- Local API ----
class ApiError extends Error {
  constructor(code) { super(code); this.code = code; }
}
async function request(path, options) {
  let response;
  try {
    response = await fetch(path, {cache: 'no-store', redirect: 'error', ...options});
  } catch {
    throw new ApiError('offline');
  }
  const body = await response.json().catch(() => ({error: 'unavailable'}));
  if (!response.ok) throw new ApiError(body.error);
  return body;
}
const query = (name, params) => request('/api/' + name + '?' + new URLSearchParams(params));

// ---- Trail. Each entry owns its selection, camera, panel and search text. ----
const session = crypto.randomUUID();
let serial = 0;
const entry = (id, label, extra) => ({uid: ++serial, id, label, yaw: 0, pitch: 0, zoom: 1, pages: 1,
  term: '', scroll: 0, pageScroll: 0, depth: 0, from: null, ...extra});
let stack = [entry(null, 'Repositories')], at = 0;
let view = 'graph', running = !reduced.matches;
const here = () => stack[at];
const mark = e => ({session, uid: e.uid, depth: e.depth});
history.scrollRestoration = 'manual';
history.replaceState(mark(here()), '');

let scene = {id: null, repos: [], rows: [], all: []}, fresh = new Set(), freshUntil = 0;
let ticket = 0;

function leave(area) {
  const e = here();
  Object.assign(e, {scroll: panel.scrollTop, pageScroll: scrollY});
  if (area) e.from = {...area, view};
}
function open(row, area) {
  if (here().id && key(row.id) === key(here().id)) return;
  // Reopening something on the trail returns to it.
  const seen = stack.findIndex((e, i) => i <= at && e.id && key(e.id) === key(row.id));
  if (seen >= 0) return jump(seen);
  leave({key: key(row.id), area});
  const {yaw, pitch, depth} = here();
  // Numbers and file names repeat between repositories, so say when the trail crosses over.
  const home = key(repositoryOf(row.id)), crossed = kindOf(row.id) !== 'repository'
    && !(here().id && key(repositoryOf(here().id)) === home);
  const repo = crossed && scene.repos.find(r => key(r.id) === home);
  stack.length = at + 1;
  stack.push(entry(row.id, (repo ? shortLabel(repo.entity) + ' ' : '') + shortLabel(row.entity), {via: row.via, yaw, pitch, depth: depth + 1}));
  at++;
  history.pushState(mark(here()), '');
  show('open');
}
// Browser Back and the page's own controls share one path.
function jump(index) {
  if (index !== at && stack[index]) history.go(stack[index].depth - here().depth);
}
addEventListener('popstate', event => {
  const state = event.state;
  if (state?.session !== session) {
    stack = [entry(null, 'Repositories')]; at = 0;
    history.replaceState(mark(here()), '');
    return show('open');
  }
  const index = stack.findIndex(e => e.uid === state.uid);
  // A withdrawn item left a gap in browser history. Return to where we were.
  if (index < 0) return history.go(here().depth - state.depth);
  if (index === at) return;
  leave();
  const back = index < at;
  at = index;
  show(back ? 'back' : 'open');
});

// ---- Loading a selection. Always asks the server, so nothing revoked is redrawn from memory. ----
async function pages(name, params, count) {
  let result;
  for (let i = 0; i < count && (!result || result.next); i++) {
    const next = await query(name, {...params, limit: PAGE, ...(result && {after: JSON.stringify(result.next)})});
    result = result ? {...next, items: [...result.items, ...next.items]} : next;
  }
  return result;
}
const cite = row => row.citations.map(c => c.uri).find(safeLink);
const linked = row => ({id: row.id, entity: row.entity, link: cite(row)});
const pull = row => ({kind: 'pull_request', name: row.title, number: row.number, state: row.state,
  author: row.author, updated_at: row.updated_at});

async function load(e) {
  const overview = await pages('overview', {}, 3);
  const repos = overview.items.map(r => ({...linked(r), entity: {kind: 'repository', name: r.name,
    updated_at: r.latest_update}, state: r, why: r.pr_count + (r.pr_count === 1 ? ' pull request' : ' pull requests')}));
  if (e.term.trim()) {
    const page = await pages('search', {text: e.term.trim()}, e.pages);
    const rows = page.items.map(r => ({...linked(r), via: r.via, why: kindOf(r.id) === 'repository' ? NAMES.repository
      : NAMES[kindOf(r.id)] + ' in ' + (repos.find(p => key(p.id) === key(repositoryOf(r.id)))?.entity.name || 'another repository')}));
    return {page, repos, entity: null, groups: [['Matches', rows]], searching: true};
  }
  if (!e.id) {
    // Satellites make each repository's recent activity visible at a glance.
    await Promise.all(repos.slice(0, 12).map(async repo => {
      const page = await query('activity', {id: key(repo.id), limit: 8});
      repo.recent = page.items.map(r => ({...linked(r), entity: pull(r)}));
    }));
    return {page: overview, repos, entity: null, groups: [['Latest activity first', repos]]};
  }
  const kind = kindOf(e.id), id = key(e.id);
  if (kind === 'repository') {
    const page = await pages('activity', {id}, e.pages);
    const rows = page.items.map(r => ({...linked(r), entity: pull(r), why: 'Opened in this repository'}));
    return {page, repos, entity: page.entity, groups: [['Recent pull requests', rows]]};
  }
  if (kind === 'path') return loadPath(e, repos);
  const page = await pages('neighbors', {id}, e.pages);
  const rows = page.items.map(r => ({...linked(r), predicate: r.predicate, closes: / closes /.test(r.reason), why:
    r.predicate === 'references' ? 'The pull request ' + r.reason
      : r.predicate === 'changed' ? 'This pull request ' + (r.detail || 'changed') + ' this file'
      : r.predicate === 'contains' ? 'The pull request was opened here'
      : kind === 'commit' ? 'This pull request lists the commit' : 'Listed in this pull request',
    compare: r.predicate === 'references' ? {status: r.status, text: r.detail} : null,
    // Following a file later needs the pull request that supports it.
    via: r.predicate === 'changed' ? e.id : undefined}));
  const pick = predicate => rows.filter(r => r.predicate === predicate);
  if (kind === 'issue') {
    return {page, repos, entity: page.entity, groups: [['Pull requests that say they close it', rows.filter(r => r.closes)],
      ['Pull requests that mention it', rows.filter(r => !r.closes)]]};
  }
  return {page, repos, entity: page.entity, groups: kind === 'commit'
    ? [['Included in', pick('includes')]]
    : [['Changed files', pick('changed')], ['Issues it refers to', pick('references')], ['Commits', pick('includes')], ['Repository', pick('contains')]]};
}
async function loadPath(e, repos) {
  const path = e.id[3][1];
  let page;
  try {
    if (!e.via) throw new ApiError('not_found');
    page = await pages('history', {id: key(e.via), path}, e.pages);
  } catch (error) {
    if (error.code !== 'not_found') throw error;
    // The supporting pull request is gone. The file may still have another.
    e.via = (await query('neighbors', {id: key(e.id), limit: 1})).items[0].id;
    page = await pages('history', {id: key(e.via), path}, e.pages);
  }
  const files = uri => safeLink(uri) && uri + '/files';
  const start = {id: e.via, entity: page.entity, link: files(page.entity.uri), why: 'Changed this file'};
  const others = page.items.map(r => ({id: r.id, entity: pull(r), link: r.citations.map(c => c.uri).at(-1),
    why: 'Also changed this file'}));
  const from = stack[at - 1]?.id && key(stack[at - 1].id) === key(e.via);
  return {page, repos, entity: {kind: 'path', name: path}, total: page.total + 1, groups: [
    ['Other pull requests that changed it', others], [from ? 'You came from' : 'Most recent match', [start]]]};
}

async function show(reason) {
  const mine = ++ticket, e = here();
  controls();
  search.value = e.term;
  panel.setAttribute('aria-busy', 'true');
  const slow = setTimeout(() => {
    if (mine === ticket && reason !== 'refresh') panel.replaceChildren(el('p', 'Loading…'));
  }, 250);
  let data;
  try {
    data = await load(e);
  } catch (error) {
    if (mine !== ticket) return;
    if (error.code === 'not_found' && e.id) return withdraw(e);
    return fail(error);
  } finally {
    clearTimeout(slow);
  }
  if (mine !== ticket) return;
  render(e, data);
  if (reason === 'back') restore(e);
  else if (reason === 'open') { panel.scrollTop = 0; focusTitle(); }
}
function withdraw(e) {
  const index = stack.indexOf(e), depth = e.depth;
  stack.splice(index, 1);
  at = Math.max(0, index - 1);
  say('That item is no longer available. Showing ' + here().label + '.', true);
  history.go(here().depth - depth);
  show('back');
}
function fail(error) {
  // Never leave earlier records on screen when they cannot be confirmed.
  scene = {id: null, repos: [], rows: [], all: []};
  place();
  const text = {offline: 'The local Nexus server is not responding. Check that it is still running, then retry.',
    denied: 'This page cannot read the local records. Open the address printed by the server.'}[error.code]
    || 'The imported records could not be read. Refresh the import, then retry.';
  const retry = el('button', 'Retry', 'retry');
  retry.onclick = () => show('open');
  panel.replaceChildren(title('Could not load'), el('p', text, 'gap'), retry);
  panel.removeAttribute('aria-busy');
  focusTitle();
}

// ---- Panel ----
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function title(text) {
  const h = el('h1', text);
  h.tabIndex = -1;
  return h;
}
function source(uri, text, about) {
  const href = safeLink(uri);
  if (!href) return null;
  const a = el('a', text);
  a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
  a.append(el('span', ' for ' + about + ', opens GitHub in a new tab', 'sr'));
  return a;
}
const name = e => e.kind === 'pull_request' || e.kind === 'issue' ? '#' + e.number + ' ' + e.name
  : e.kind === 'commit' ? e.name.slice(0, 12) : e.name;
const when = time => time ? ago(time, Date.now()) + ' (' + new Date(time).toLocaleString() + ')' : 'no recorded activity';

function item(row) {
  const li = el('li'), b = el('button', undefined, 'item'), e = row.entity;
  b.append(name(e));
  if (e.state) b.append(' ', el('span', e.state, 'tag ' + e.state));
  if (row.compare?.status === 'conflicting') b.append(' ', el('span', 'check this', 'tag new'));
  if (fresh.has(key(row.id))) b.append(' ', el('span', 'updated', 'tag new'));
  const meta = [row.why, e.author && 'by ' + e.author, e.updated_at && when(e.updated_at)].filter(Boolean).join(' · ');
  if (meta) b.append(el('small', meta));
  if (row.compare) b.append(el('small', row.compare.text));
  if (row.recent?.[0]) b.append(el('small', 'Latest: ' + name(row.recent[0].entity)));
  if (row.state?.stale) b.append(el('small', 'Stale. ' + explain(row.state.reason)));
  if (stack.some((s, i) => i < at && s.id && key(s.id) === key(row.id))) b.append(el('small', '↩ On your trail'));
  b.dataset.key = key(row.id);
  b.onclick = () => open(row, 'panel');
  li.append(b);
  const a = source(row.link, 'Source ↗', name(e));
  if (a) li.append(a);
  return li;
}

function render(e, data) {
  const {page, entity, repos, groups} = data, rows = groups.flatMap(g => g[1]);
  panel.replaceChildren();
  panel.removeAttribute('aria-busy');
  const top = el('div', undefined, 'top');
  top.append(el('span', data.searching ? 'Search' : entity ? NAMES[entity.kind] : 'Overview', 'eyebrow'));
  const a = entity && source(entity.uri, 'GitHub ↗', name(entity));
  if (a) top.append(a);
  const plural = (n, one) => n + ' ' + one + (n === 1 ? '' : one.endsWith('y') ? '' : 's');
  const repoCount = page.total === 1 ? '1 repository' : page.total + ' repositories';
  panel.append(top, title(data.searching ? plural(page.total, 'result') + ' for “' + e.term.trim() + '”'
    : entity ? name(entity) : repoCount));
  const add = (text, cls) => text && panel.append(el('p', text, cls));
  const state = entity && repos.find(r => key(r.id) === key(repositoryOf(e.id)))?.state;

  if (entity?.kind === 'repository') add(entity.description);
  if (entity && entity.kind !== 'repository' && state) {
    add([state.name, entity.state, entity.author && 'by ' + entity.author,
      entity.updated_at && when(entity.updated_at)].filter(Boolean).join(' · '));
  }
  if (entity?.kind === 'path') add('A shared file shows overlap. It does not show that one change caused another.', 'note');
  if (entity?.kind === 'issue') add('These links come from pull request descriptions. They show what authors wrote, not that the work is finished.', 'note');
  if (entity?.kind === 'commit') add('The record does not say which of the pull request’s files this commit changed.', 'note');
  if (state) add('Last read from GitHub ' + when(state.refreshed_at));
  else if (!data.searching && page.refreshed_at) add('Pick a repository to see what changed. Distance between nodes has no meaning.');
  if (state?.stale) add('Stale. ' + explain(state.reason) + ' Showing the last saved records.', 'gap');
  else if (page.coverage !== 'complete' && page.as_of) {
    // The listing reason only applies when the listing is what was cut short.
    add('Incomplete. ' + (state && !state.complete ? explain(state.reason)
      : data.searching || !entity ? 'At least one import left out older or truncated activity.'
      : 'Some files, commits or issue references were not read. Refresh to try again.'), 'gap');
  }
  if (!e.id && !data.searching && !page.total) {
    add('Nothing has been imported yet. Import a public repository, then retry:');
    panel.append(el('code', 'python3 -m nexus.import_github import owner/name --db <your database>'));
    const retry = el('button', 'Retry', 'retry');
    retry.onclick = () => show('open');
    panel.append(document.createElement('br'), retry);
  }
  for (const [heading, list] of groups) {
    if (!list.length && !(entity && list === groups[0][1]) && !data.searching) continue;
    const h = el('h2', heading), ul = el('ul');
    h.id = 'group-' + panel.querySelectorAll('ul').length;
    ul.setAttribute('role', 'list');
    ul.setAttribute('aria-labelledby', h.id);
    ul.append(...list.map(item));
    panel.append(h, ul);
    if (!list.length) add(page.coverage === 'complete' ? 'None found.' : 'None found in the imported records.');
  }
  if (page.next && (e.id || data.searching)) {
    const more = el('button', 'Show more (' + rows.length + ' of ' + (data.total || page.total) + ')', 'more');
    more.onclick = async () => {
      e.pages++;
      const scroll = panel.scrollTop, count = rows.length;
      await show('more');
      panel.scrollTop = scroll;
      panel.querySelectorAll('.item')[count]?.focus({preventScroll: true});
    };
    panel.append(more);
  }
  const others = repos.filter(r => !e.id || key(r.id) !== key(e.id));
  if (view === 'list' && entity?.kind === 'repository' && others.length) {
    const ul = el('ul');
    ul.append(...others.map(item));
    panel.append(el('h2', 'Other repositories'), ul);
  }
  scene = {id: data.searching ? null : e.id, entity, repos, rows: data.searching || !e.id ? [] : rows,
    all: data.searching ? rows : []};
  place();
}
function focusTitle() {
  panel.querySelector('h1')?.focus({preventScroll: true});
}
function restore(e) {
  if (!e.from) { panel.scrollTop = 0; return focusTitle(); }
  if (e.from.view === view) { panel.scrollTop = e.scroll; scrollTo(0, e.pageScroll); }
  const area = e.from.area === 'world' && view === 'graph' ? world : panel;
  const control = [area, panel].flatMap(a => [...a.querySelectorAll('[data-key]')]).find(b => b.dataset.key === e.from.key);
  if (!control) return focusTitle();
  control.classList.add('from');
  control.focus({preventScroll: e.from.view === view});
}
function say(text, warn) {
  $('status').textContent = text;
  $('status').className = warn ? 'warn' : '';
}

// ---- Controls ----
function controls() {
  $('trail').replaceChildren(...stack.slice(0, at + 1).flatMap((e, i) => {
    const b = el('button', e.label);
    if (i === at) b.setAttribute('aria-current', 'page');
    b.onclick = () => jump(i);
    return i ? ['›', b] : [b];
  }));
  $('trail').scrollLeft = $('trail').scrollWidth;
  $('back').disabled = at === 0;
  document.querySelector('.scene').classList.toggle('list', view === 'list');
  for (const id of ['graph', 'list']) $(id).setAttribute('aria-pressed', view === id);
  $('motion').textContent = running ? 'Pause' : 'Play';
  $('motion').setAttribute('aria-label', (running ? 'Pause' : 'Play') + ' motion');
}
for (const id of ['graph', 'list']) $(id).onclick = () => { view = id; show('view'); };
$('back').onclick = () => jump(at - 1);
$('home').onclick = () => {
  Object.assign(stack[0], {yaw: 0, pitch: 0, zoom: 1, term: '', from: null, scroll: 0});
  if (at) jump(0); else show('open');
};
$('motion').onclick = () => { running = !running; controls(); wake(); };
reduced.onchange = () => { running = !reduced.matches; controls(); wake(); };
const zoom = amount => { const e = here(); e.zoom = Math.max(.6, Math.min(2.2, e.zoom + amount)); wake(); };
$('plus').onclick = () => zoom(.2);
$('minus').onclick = () => zoom(-.2);
let typing;
search.oninput = () => {
  Object.assign(here(), {term: search.value, pages: 1});
  clearTimeout(typing);
  typing = setTimeout(() => show('search'), 180);
};
search.onkeydown = event => {
  if (event.key === 'Escape' && search.value) { event.preventDefault(); search.value = ''; search.oninput(); }
  if (event.key === 'ArrowDown') { event.preventDefault(); panel.querySelector('.item')?.focus(); }
};

$('refresh').onclick = async () => {
  const button = $('refresh');
  if (button.getAttribute('aria-disabled') === 'true') return;
  button.setAttribute('aria-disabled', 'true');
  button.textContent = 'Refreshing…';
  say('Checking GitHub…');
  try {
    const result = await request('/api/refresh', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    fresh = new Set(result.changed.map(key));
    freshUntil = performance.now() + 4000;
    await prune();
    const focused = document.activeElement?.dataset?.key, inWorld = world.contains(document.activeElement);
    const scroll = panel.scrollTop;
    await show('refresh');
    panel.scrollTop = scroll;
    if (focused) [...(inWorld ? world : panel).querySelectorAll('[data-key]')].find(b => b.dataset.key === focused)?.focus({preventScroll: true});
    const behind = result.repositories.filter(r => r.stale || r.status !== 'committed');
    const changed = result.changed.length;
    if (behind.length) {
      const retry = behind.map(r => r.retry_at).filter(Boolean).sort().at(-1);
      say('Stale: ' + behind.length + ' of ' + result.repositories.length + ' not fully refreshed. ' + explain(behind[0].reason)
        + ' Saved records are still shown.' + (retry ? ' Try again after ' + new Date(retry).toLocaleTimeString() + '.' : ''), true);
    } else say('Refreshed ' + new Date().toLocaleTimeString() + '. ' + (changed ? changed + (changed === 1 ? ' item' : ' items') + ' updated.' : 'Nothing new. GitHub can take a minute to show the latest changes.'));
  } catch (error) {
    say(error.code === 'busy' ? 'A refresh is already running.' : 'Refresh failed. The records shown may be out of date.', true);
  } finally {
    button.removeAttribute('aria-disabled');
    button.textContent = 'Refresh';
  }
};
// Withdrawn items must leave the trail too, not only the current view.
async function prune() {
  const current = here();
  const kept = await Promise.all(stack.map(async e => {
    if (!e.id || e === current) return true;
    try {
      const page = await query('neighbors', {id: key(e.id), limit: 1});
      if (page.entity.kind === 'repository') e.label = shortLabel(page.entity);
      return true;
    } catch (error) {
      return error.code !== 'not_found';
    }
  }));
  stack = stack.filter((_, i) => kept[i]);
  at = stack.indexOf(current);
}

// ---- Scene. Labels are real buttons. The canvas only draws. ----
let nodes = [], width = 0, height = 0, time = 0;
const camera = {x: 0, y: 0, z: 0, scale: 1, yaw: 0, pitch: 0};
function goal() {
  const e = here(), id = scene.id;
  let target = [0, 0, 0], scale = 1;
  if (id) {
    const repo = position(repositoryOf(id)), own = position(id);
    target = own.map((v, i) => v * .45 + repo[i] * .55);
    scale = 2.1;
  }
  return {x: target[0], y: target[1], z: target[2], scale: scale * e.zoom, yaw: e.yaw, pitch: e.pitch};
}
function place() {
  nodes.forEach(n => n.button?.remove());
  nodes = [];
  const seen = new Set();
  const add = (row, role, withLabel = true) => {
    if (seen.has(key(row.id))) return;
    seen.add(key(row.id));
    const kind = kindOf(row.id), e = row.entity;
    const n = {row, role, pos: position(row.id), tone: TONES[kind], glow: glow(e.updated_at, Date.now()),
      recent: e.updated_at && Date.now() - Date.parse(e.updated_at) < 86400000, isNew: fresh.has(key(row.id))};
    if (withLabel) {
      const b = el('button', undefined, 'node ' + role);
      const sub = role === 'active' ? NAMES[kind] : kind === 'pull_request' || kind === 'issue' ? e.name.replace(/^\[.*?\]\s*/, '')
        : kind === 'path' ? e.name.split('/').slice(0, -1).join('/') || 'top level'
        : kind === 'repository' ? (e.updated_at ? 'updated ' + ago(e.updated_at, Date.now()) : 'repository') : 'commit';
      b.append(el('b', shortLabel(e)), el('small', sub));
      b.title = name(e);
      b.dataset.key = key(row.id);
      b.style.setProperty('--tone', TONES[kind]);
      if (role === 'active') b.setAttribute('aria-current', 'true');
      b.onclick = () => open(row, 'world');
      world.append(b);
      n.button = b;
    }
    nodes.push(n);
  };
  const {id, entity, repos, rows, all} = scene, limit = width < 420 ? 6 : width < 700 ? 9 : 13;
  if (id && entity) add({id, entity: kindOf(id) === 'repository'
    ? {...entity, updated_at: repos.find(r => key(r.id) === key(id))?.entity.updated_at} : entity}, 'active');
  const list = id ? rows : all, names = labeled(list, limit);
  list.forEach(row => add(row, id ? 'neighbor' : 'match', names.has(key(row.id))));
  if (!all.length) repos.forEach((repo, i) => {
    add(repo, id ? 'context' : 'overview', !id || i < 6);
    if (!id) repo.recent?.forEach(row => add(row, 'satellite', false));
  });
  $('shown').textContent = list.length > names.size ? names.size + ' of ' + list.length + ' labeled. The list has them all.' : '';
  measure();
  wake();
}
function measure() {
  for (const n of nodes) if (n.button) { n.w = n.button.offsetWidth; n.h = n.button.offsetHeight; }
}

// Deterministic decoration. Only the bright lines between labeled nodes carry meaning.
let seed = 49;
const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const points = [], strands = [], stars = Array.from({length: 170}, () => [rand(), rand(), rand()]);
for (const side of [-1, 1]) {
  const start = points.length;
  for (let j = 0; j < 560; j++) {
    const y = rand() * 2 - 1, a = rand() * Math.PI * 2, q = Math.sqrt(1 - y * y), v = q * Math.cos(a), w = q * Math.sin(a);
    const f = .95 + .06 * Math.cos(17 * y + 4 * v) * Math.sin(12 * v - 5 * w) + .03 * Math.sin(18 * w + 7 * y);
    points.push([side * (.5 + .52 * v * f - .05 * y * y), y * f * .92 + .07 * v * v, w * f * .88 - .16 * y, rand()]);
  }
  for (let j = start; j < points.length; j++) {
    const p = points[j], near = [];
    for (let k = start; k < j; k++) {
      const q = points[k], d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2;
      if (d < .055) near.push([d, k]);
    }
    near.sort((a, b) => a[0] - b[0]).slice(0, 4).forEach(n => strands.push([j, n[1]]));
  }
}

function draw() {
  if (!width) return;
  const {yaw, pitch, scale} = camera, ca = Math.cos(yaw), sa = Math.sin(yaw), ct = Math.cos(pitch), st = Math.sin(pitch);
  const radius = Math.min(width * .46, height * .48) * scale;
  const project = ([px, py, pz]) => {
    const x = px - camera.x, y = py - camera.y, z = pz - camera.z;
    const u = z * ca - x * sa, d = u * ct + y * st, k = radius / Math.max(.35, 1.1 - d * .32);
    return [width / 2 + k * (x * ca + z * sa), height / 2 + k * (y * ct - u * st), d];
  };
  ctx.clearRect(0, 0, width, height);
  for (const [x, y, a] of stars) { ctx.fillStyle = 'rgba(165,205,255,' + a * .38 + ')'; ctx.fillRect(x * width, y * height, 1, 1); }
  const dots = points.map(project);
  ctx.globalAlpha = scene.id ? .3 : .75;
  ctx.lineWidth = .65;
  for (let side = 0; side < 2; side++) for (let front = 0; front < 2; front++) {
    ctx.beginPath();
    for (const [a, b] of strands) {
      if ((a >= 560) !== !!side || (dots[a][2] > 0) !== !!front) continue;
      ctx.moveTo(dots[a][0], dots[a][1]); ctx.lineTo(dots[b][0], dots[b][1]);
    }
    ctx.strokeStyle = (side ? 'rgba(124,112,248,' : 'rgba(70,170,215,') + (front ? '.34)' : '.13)');
    ctx.stroke();
  }
  dots.forEach(([x, y, z], i) => {
    ctx.fillStyle = (i >= 560 ? 'rgba(150,140,255,' : 'rgba(90,210,220,') + (.4 + z * .25) + ')';
    ctx.fillRect(x, y, 1.3 + points[i][3], 1.3 + points[i][3]);
  });
  ctx.globalAlpha = 1;

  for (const n of nodes) [n.x, n.y] = project(n.pos);
  const active = nodes.find(n => n.role === 'active');
  const line = (a, b, color, w) => { ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); };
  let hub;
  for (const n of nodes) {
    if (active && n.role === 'neighbor') { line(active, n, '#62ffdd30', 6); line(active, n, '#62ffddcc', n.button ? 1.6 : .8); }
    // Each repository's satellites follow it in the list.
    if (n.role === 'overview') hub = n;
    if (n.role === 'satellite' && hub) line(hub, n, '#62ffdd66', 1);
  }
  const taken = [], burst = Math.max(0, (freshUntil - performance.now()) / 4000);
  for (const n of nodes) {
    const quiet = n.role === 'context', main = n.role === 'active';
    const pulse = running && n.recent && !quiet ? .5 + .5 * Math.sin(time * 2.4 + n.pos[0] * 9) : .4;
    const extra = n.isNew && running ? burst * 34 : 0;
    const size = (main ? 30 : n.role === 'overview' ? 26 : quiet ? 9 : 15) * (.65 + n.glow * .5) + pulse * 6 * n.glow + extra;
    const g = ctx.createRadialGradient(n.x, n.y, 0, n.x, n.y, size);
    const alpha = Math.round((.35 + .6 * n.glow) * 200).toString(16).padStart(2, '0');
    g.addColorStop(0, n.tone + alpha); g.addColorStop(.28, n.tone + '50'); g.addColorStop(1, n.tone + '00');
    ctx.fillStyle = g; ctx.fillRect(n.x - size, n.y - size, size * 2, size * 2);
    ctx.fillStyle = quiet ? n.tone : '#e8ffff'; ctx.beginPath(); ctx.arc(n.x, n.y, main ? 4.5 : n.button ? 3 : 2.2, 0, 7); ctx.fill();
    if (n.isNew) { ctx.strokeStyle = '#ffd58c'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(n.x, n.y, 9, 0, 7); ctx.stroke(); }
  }
  for (const n of nodes) {
    if (!n.w) continue;
    // Take the nearest free place above or below the point, then settle for an overlap.
    const bw = n.w / 2 + 2, bh = n.h / 2 + 2, gap = bh + 10, side = n.y < height * .35 ? -1 : 1, options = [];
    const bx = Math.max(bw, Math.min(width - bw, n.x)), fit = v => Math.max(bh, Math.min(height - bh, v));
    const clear = v => !taken.some(([x, y, w, h]) => Math.abs(x - bx) < w + bw && Math.abs(y - v) < h + bh);
    for (let k = 0; k < height; k += 8) options.push(fit(n.y + side * (gap + k)), fit(n.y - side * (gap + k)));
    const by = options.find(clear) ?? options[0];
    taken.push([bx, by, bw, bh]);
    n.button.style.left = bx + 'px'; n.button.style.top = by + 'px';
    ctx.setLineDash([2, 3]); line(n, {x: bx, y: by}, '#8fa3c088', 1); ctx.setLineDash([]);
  }
}

let frame = 0, last = 0;
function wake() { if (!frame) { last = performance.now(); frame = requestAnimationFrame(tick); } }
function tick(now) {
  frame = 0;
  const step = Math.min(.1, (now - last) / 1000), to = goal();
  last = now;
  let moving = false;
  for (const k of Object.keys(camera)) {
    const d = to[k] - camera[k];
    if (!running || Math.abs(d) < .0001) camera[k] = to[k];
    else { camera[k] += d * Math.min(1, step * 9); moving = true; }
  }
  if (running) time += step;
  draw();
  if (moving || (running && view === 'graph' && nodes.some(n => n.recent || n.isNew))) frame = requestAnimationFrame(tick);
}
let drag = null, press = null;
canvas.onpointerdown = e => { if (e.isPrimary) { canvas.setPointerCapture(e.pointerId); drag = press = [e.clientX, e.clientY]; } };
canvas.onlostpointercapture = () => { drag = null; };
canvas.onpointermove = e => {
  if (!drag || !e.isPrimary) return;
  if (press && Math.hypot(e.clientX - press[0], e.clientY - press[1]) > 5) press = null;
  const s = here();
  s.yaw += (e.clientX - drag[0]) * .009;
  s.pitch = Math.max(-1.2, Math.min(1.2, s.pitch - (e.clientY - drag[1]) * .008));
  Object.assign(camera, {yaw: s.yaw, pitch: s.pitch});
  drag = [e.clientX, e.clientY];
  wake();
};
canvas.onpointerup = e => {
  if (!press || !e.isPrimary) return;
  const box = canvas.getBoundingClientRect(), far = n => Math.hypot(n.x - e.clientX + box.left, n.y - e.clientY + box.top);
  const hit = nodes.filter(n => far(n) < 18).sort((a, b) => far(a) - far(b))[0];
  if (hit) open(hit.row, 'world');
};
new ResizeObserver(() => {
  const was = width;
  width = world.clientWidth; height = world.clientHeight;
  const ratio = Math.min(2, devicePixelRatio || 1);
  canvas.width = width * ratio; canvas.height = height * ratio;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  if (width && !was) place(); else { measure(); wake(); }
}).observe(world);

show('start');
