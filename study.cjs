/* Run: node study.cjs ANDPlus-Spacetime-Lattice.html > study.json */
'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto');
const html = fs.readFileSync(process.argv[2], 'utf8');
const engine = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const search = html.slice(html.indexOf('function newSearch('), html.indexOf('let resultPointer'));
const env = vm.createContext({crypto:crypto.webcrypto});
vm.runInContext(engine + '\n' + search + '\nlet chosen=1; Object.assign(globalThis,{World,defaults,attachIndex,detachIndex,newSearch,positionLookup});',env);
function trial(intake, snapshots) {
  const w = new env.World(env.defaults);
  env.attachIndex(w, 0);
  const root = w.archive.get(1);
  root.profile = w.program({...w.programs[root.profile], intake});
  const stats = [], slices = {};
  function sample(){
    const living = [...w.cells.values()].filter(c=>c.id);
    const radius = Math.max(...living.map(c=>c.p.reduce((s,n)=>s+Math.abs(n),0)));
    if(w.grid.size!==living.length+1 || w.archive.size!==w.births+6 ||
       living.length!==6+w.births-w.removed) throw Error('accounting');
    for(const [i,j] of w.links.values()){
      const a=w.cells.get(i), b=w.cells.get(j);
      if(!a||!b||a.p.reduce((s,v,k)=>s+Math.abs(v-b.p[k]),0)!==1) throw Error('link');
    }
    stats.push([w.tick,living.length,w.births,w.removed,w.links.size,radius]);
    if(snapshots && [0,24,48].includes(w.tick)) slices[w.tick]=living.map(c=>[...c.p,c.role]);
  }
  sample();
  for(let tick=1;tick<=48;tick++){
    w.advance(); w.advance(); sample();
  }
  const selected = [...w.cells.values()].filter(c=>c.id).map(c=>[c.id,c.role,c.sign,c.p,c.energy,c.reserve,c.budded,c.parent]);
  const digest = crypto.createHash('sha256').update(JSON.stringify([selected,[...w.links.values()]])).digest('hex');
  env.detachIndex(w);
  return {stats,slices,digest};
}
const runs = [4,1].map(intake=>{
  const first=trial(intake,true), second=trial(intake,false);
  if(first.digest!==second.digest||JSON.stringify(first.stats)!==JSON.stringify(second.stats)) throw Error('repeat');
  return first;
});
const w = new env.World(env.defaults);env.attachIndex(w,0);
function query(position,time) {
  const refs=env.positionLookup(time,position,false,w);
  return env.newSearch(w,position,{p:position,t:time},refs);
}
const p=[431,0,0], first=query(p,null), second=query(p,null), exact=query(p,first.t);
if(first.search.matches.length!==0 || second.search.matches.length!==1 ||
   second.search.matches[0].id!==first.id || !exact.search.matches.some(r=>r.id===first.id) ||
   w.cells.size!==7) throw Error('recorded lookup');
console.log(JSON.stringify({source_sha256:crypto.createHash('sha256').update(html).digest('hex'),
 node:process.version,platform:process.platform,architecture:process.arch,runs,
 query:[first,second,exact].map(c=>({id:c.id,t:c.t,hits:c.search.matches.map(r=>r.id)}))}));
