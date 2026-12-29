// Pure helpers for the explorer page. No DOM, network or stored state.

export const key = id => JSON.stringify(id);
export const kindOf = id => id[2];
export const repositoryOf = id => [id[0], id[1], 'repository', [id[3][0]]];

function* randoms(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  for (;;) {
    h = Math.imul(h ^ (h >>> 15), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    h ^= h >>> 16;
    yield (h >>> 0) / 4294967296;
  }
}

function direction(text) {
  const next = randoms(text);
  const y = next.next().value * 1.5 - .75, a = next.next().value * Math.PI * 2, r = Math.sqrt(1 - y * y);
  return [r * Math.cos(a), y, r * Math.sin(a), next.next().value];
}

const REACH = {pull_request: [.2, .1], issue: [.26, .1], commit: [.3, .08], path: [.36, .12]};

// A position depends on the entity's own ID and nothing else. Refreshes, other results
// and hidden records cannot move it.
export function position(id) {
  const [x, y, z] = direction(key(repositoryOf(id)));
  const home = [x * .6, y * .6, z * .5];
  if (kindOf(id) === 'repository') return home;
  const [near, spread] = REACH[kindOf(id)];
  const [u, v, w, d] = direction(key(id));
  const reach = near + spread * d;
  return [home[0] + u * reach, home[1] + v * reach, home[2] + w * reach];
}

// 1 for activity now, fading to a steady floor. An idle repository stays visible.
export function glow(updated, now) {
  if (!updated) return .25;
  const days = Math.max(0, now - Date.parse(updated)) / 86400000;
  return .25 + .75 * Math.exp(-days / 10);
}

export function ago(time, now) {
  if (!time) return 'no recorded activity';
  const s = Math.max(0, now - Date.parse(time)) / 1000;
  for (const [size, unit] of [[86400, 'd'], [3600, 'h'], [60, 'm']]) {
    if (s >= size) return Math.floor(s / size) + unit + ' ago';
  }
  return 'just now';
}

export function shortLabel(entity) {
  if (entity.kind === 'pull_request' || entity.kind === 'issue') return '#' + entity.number;
  if (entity.kind === 'commit') return entity.name.slice(0, 7);
  if (entity.kind === 'path') return entity.name.split('/').pop();
  return entity.name.split('/').pop();
}

// Label a bounded set, taking turns between kinds so many files cannot crowd out commits.
export function labeled(rows, limit) {
  const groups = new Map();
  for (const row of rows) {
    const kind = kindOf(row.id);
    if (!groups.has(kind)) groups.set(kind, []);
    groups.get(kind).push(row);
  }
  const picked = new Set(), queues = [...groups.values()];
  for (let i = 0; picked.size < Math.min(limit, rows.length); i++) {
    for (const queue of queues) if (queue[i] && picked.size < limit) picked.add(key(queue[i].id));
  }
  return picked;
}

const REASONS = {
  item_limit: 'Only the most recently updated pull requests were imported. Older ones may exist.',
  page_limit: 'The import stopped at its page limit.',
  provider_cap: 'GitHub cut this list short.',
  inconsistent: 'The list changed while it was being read.',
  rate_limited: 'GitHub’s request limit stopped the last refresh.',
  request_limit: 'The last refresh used up its request budget.',
  unavailable: 'GitHub could not be reached on the last refresh.',
  invalid_response: 'GitHub sent an unexpected response on the last refresh.',
};
export const explain = reason => REASONS[reason] || 'Some records may be missing.';

// Source links come from records. Only open GitHub over HTTPS.
export function safeLink(uri) {
  try {
    const url = new URL(uri);
    return url.protocol === 'https:' && url.hostname === 'github.com' ? url.href : null;
  } catch {
    return null;
  }
}
