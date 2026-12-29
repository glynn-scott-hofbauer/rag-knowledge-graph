import {test} from 'node:test';
import assert from 'node:assert/strict';
import {explain, glow, labeled, position, repositoryOf, safeLink} from '../nexus/web/model.js';

const id = (kind, ...parts) => ['tenant', 'github-public:a/b', kind, parts];

test('positions depend only on the entity and stay near its repository', () => {
  const repo = id('repository', '1');
  assert.deepEqual(position(repo), position([...repo]));
  for (const other of [id('pull_request', '1', 7), id('path', '1', 'src/a.py'), id('commit', '1', 'f'.repeat(40))]) {
    assert.deepEqual(repositoryOf(other), repo);
    const distance = Math.hypot(...position(other).map((v, i) => v - position(repo)[i]));
    assert.ok(distance > .15 && distance < .6, String(distance));
  }
  assert.notDeepEqual(position(id('path', '1', 'a')), position(id('path', '2', 'a')));
});

test('labels are bounded and shared between kinds', () => {
  const rows = [...Array(30).keys()].map(i => ({id: id('path', '1', 'f' + i)}));
  rows.push({id: id('commit', '1', 'a')}, {id: id('repository', '1')});
  const picked = labeled(rows, 6);
  assert.equal(picked.size, 6);
  assert.ok(picked.has(JSON.stringify(id('commit', '1', 'a'))) && picked.has(JSON.stringify(id('repository', '1'))));
  assert.equal(labeled(rows.slice(0, 2), 6).size, 2);
});

test('activity fades but never vanishes, and only GitHub links open', () => {
  const now = Date.parse('2026-12-29T00:00:00Z');
  assert.equal(glow('2026-12-29T00:00:00Z', now), 1);
  assert.ok(glow('2020-01-01T00:00:00Z', now) >= .25 && glow(null, now) === .25);
  assert.equal(safeLink('https://github.com/a/b'), 'https://github.com/a/b');
  for (const bad of ['javascript:alert(1)', 'http://github.com/a', 'https://github.com.evil.example/', null]) assert.equal(safeLink(bad), null);
  assert.ok(explain('item_limit') !== explain('something new'));
});
