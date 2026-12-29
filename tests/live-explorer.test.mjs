// Exercise the standalone page's model without a DOM, network or GitHub credentials.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../docs/nexus-live.html',import.meta.url),'utf8');
const source = html.match(/<script>([\s\S]+?)<\/script>/)[1];
const { synchronize } = runInNewContext(source+'\n({synchronize})');
const row = (number,work,pr=true)=>({
  number, title:'['+work+'] Example', state:'open', updated_at:'2026-12-01T10:00:00Z',
  pull_request:pr?{}:undefined
});
const sha = 'f'.repeat(40);
const feed = [row(40,'P1-F01-W02'),row(31,'P1-F01-W02',false),row(20,'P1-F01-W01')];
function page(path) {
  if (path.startsWith('/issues?')) return {rows:feed};
  if (path.includes('/files?')) return {rows:[{filename:'docs/example.md',status:'modified'}]};
  if (path.includes('/commits?')) return {rows:[{sha,commit:{message:'Change example'}}]};
  throw Error('Unexpected path');
}
const ids = n=>Array.from(n.edges,e=>e.to.id);

test('work ID, shared paths and commit membership have distinct links',async()=>{
  const {graph}=await synchronize(new Map(),page);
  assert.deepEqual(ids(graph.get('issue31')),['pr40']);
  assert.deepEqual(ids(graph.get('path:docs/example.md')),['pr40','pr20']);
  assert.deepEqual(ids(graph.get('sha:'+sha)),['pr40','pr20']);
  assert.deepEqual(ids(graph.get('pr40')),['issue31','path:docs/example.md','sha:'+sha]);
});

test('refresh reuses unchanged PRs and removes old edges after a change or removal',async()=>{
  const {details}=await synchronize(new Map(),page);
  const repeat=await synchronize(details,path=>{
    assert.match(path,/^\/issues\?/);
    return page(path);
  });
  assert.equal(repeat.gaps,0);
  const updated=await synchronize(details,path=>path.startsWith('/issues?')
    ? {rows:[{...feed[0],updated_at:'2026-12-02T10:00:00Z'}]} : {rows:[]});
  assert.deepEqual(Array.from(updated.graph.keys()),['root','pr40']);
  assert.equal(updated.details.size,1);
});

test('incomplete pages and failed detail requests are flagged and missing pages retried',async()=>{
  const result=await synchronize(new Map(),path=>{
    if (path.includes('/files?')) throw Error('Offline');
    return {...page(path),more:true};
  });
  assert.equal(result.gaps,2);
  assert.equal(result.more,true);
  assert.equal(result.partial,true);
  assert.equal(result.graph.has('path:docs/example.md'),false);
  const retry=await synchronize(result.details,page);
  assert.equal(retry.gaps,0);
  assert.equal(retry.graph.has('path:docs/example.md'),true);
});

test('loss of public access fails the snapshot and invalid feed identifiers are rejected',async()=>{
  await assert.rejects(synchronize(new Map(),path=>{
    if (path.startsWith('/issues?')) return page(path);
    throw Object.assign(Error('Denied'),{denied:true});
  }),/Denied/);
  await assert.rejects(synchronize(new Map(),()=>({rows:[row('../bad','Test')]})),/Invalid feed/);
});
