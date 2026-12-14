import test from 'node:test';
import assert from 'node:assert/strict';
import {archiveRaw,readArchives} from '../storage-backup.js';

class Store {
 constructor(){this.values=new Map();this.failWrites=false;}
 get length(){return this.values.size;}
 key(i){return [...this.values.keys()][i]??null;}
 getItem(k){return this.values.get(k)??null;}
 setItem(k,v){if(this.failWrites)throw new Error('quota');this.values.set(k,String(v));}
}

test('same dataset, different raw records are never overwritten; repeat is idempotent',()=>{
 const s=new Store(),first=archiveRaw(s,'obs','{"note":"first"}','same-id');
 const second=archiveRaw(s,'obs','{"note":"second"}','same-id');
 const again=archiveRaw(s,'obs','{"note":"first"}','same-id');
 assert.ok(first.persisted&&second.persisted&&again.persisted);
 assert.notEqual(first.entry.key,second.entry.key);assert.equal(again.entry.key,first.entry.key);
 assert.deepEqual(new Set(readArchives(s,'obs').map(b=>b.originalRaw)),new Set(['{"note":"first"}','{"note":"second"}']));
});

test('quota failure returns original raw for download and does not write any key',()=>{
 const s=new Store();s.failWrites=true;const raw='{broken json';const result=archiveRaw(s,'scenario',raw,'old');
 assert.equal(result.persisted,false);assert.equal(result.entry.originalRaw,raw);assert.equal(s.length,0);
});

test('an unreadable existing archive is also retained verbatim',()=>{
 const s=new Store();s.setItem('obs.archive.old','{bad');
 const recovered=readArchives(s,'obs');assert.equal(recovered[0].originalRaw,'{bad');assert.equal(recovered[0].unreadableArchive,true);
 assert.equal(archiveRaw(s,'obs','new raw','old').persisted,true);assert.equal(s.getItem('obs.archive.old'),'{bad');
});
