const fs = require('node:fs');
const assert = require('node:assert/strict');
const scripts = JSON.parse(fs.readFileSync(0, 'utf8'));
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
const main = new AsyncFunction('github', 'context', 'core', 'process', 'fetch', 'AbortSignal', scripts.merge);
const watchdog = new AsyncFunction('github', 'context', 'core', scripts.watchdog);
const sha = 'a'.repeat(40), otherSha = 'b'.repeat(40);
const method = '<!-- codex-review-request-method:user-comment:v1 -->';
const old = '2026-01-01T00:00:00.000Z';
const request = (login='trebonaci', version=true) => ({user:{login},created_at:old,
  body:`@codex review\n\n<!-- codex-review-requested:${sha}:${old} -->${version?'\n'+method:''}`});
const state = (status, commit=sha) => ({user:{login:'chatgpt-codex-connector[bot]'},
  body:`<!-- codex-review-state:v1 ${JSON.stringify({code_review:{status,commit_sha:commit}})} -->`});
async function run(options={}) {
  let comments = options.comments || [];
  const pr={number:1,head:{ref:'claude/test',sha,repo:{full_name:'trebonaci/radnice'}},
    user:{login:'claude[bot]'},state:'open',draft:false,
    labels:[{name:'ke-kontrole'},...(options.escalated?[{name:'potrebuje-cloveka'}]:[])]};
  const calls={posts:[],gets:[],failures:[],labels:[],notes:[],merges:0};
  const github={rest:{
    pulls:{list:'prs',listFiles:'files',listReviews:'reviews',listReviewComments:'reviewComments',
      get:async()=>({data:{...pr,head:{...pr.head,sha:options.liveSha||sha}}}),
      merge:async()=>{calls.merges++;}},
    issues:{listComments:'comments',addLabels:async x=>calls.labels.push(x),
      createComment:async x=>calls.notes.push(x)},
    checks:{listForRef:async()=>({data:{check_runs:[{status:'completed',conclusion:options.ci||'success'}]}})},
    repos:{getCommit:async()=>({data:{author:{login:'claude[bot]'},files:[],
      commit:{message:'Change',committer:{date:old}}}})},
    actions:{listWorkflowRunsForRepo:async()=>({data:{workflow_runs:[]}}),createWorkflowDispatch:async()=>{}},
  },paginate:async kind=>({prs:[pr],files:options.protected?[{filename:'AGENTS.md'}]:[],
    comments,reviews:[],reviewComments:[]}[kind]),
  graphql:async()=>({repository:{pullRequest:{reviewThreads:{nodes:[]}}}})};
  const core={info:()=>{},warning:()=>{},setFailed:x=>calls.failures.push(x)};
  const fetch=async(url,args)=>{
    assert.equal(args.headers.Authorization,'Bearer fake-token');
    if(args.method==='POST'){
      calls.posts.push({url,body:JSON.parse(args.body).body});
      if(options.postThrows) throw new Error('simulated network uncertainty');
      return {status:options.postStatus||201};
    }
    calls.gets.push(url);
    return {ok:!options.authStatus,status:options.authStatus||200,
      json:async()=>({login:options.login||'trebonaci',type:options.type||'User'})};
  };
  const process={env:{CODEX_REVIEW_REQUEST_TOKEN:options.noToken?'':'fake-token'}};
  const context={repo:{owner:'trebonaci',repo:'radnice'}};
  try {await (options.watchdog?watchdog(github,context,core):main(github,context,core,process,fetch,AbortSignal));}
  catch(error){if(!options.postThrows) throw error;calls.failures.push(error.message);}
  return calls;
}
const tests=[];
function test(name, fn){tests.push([name,fn]);}
test('one request for new SHA',async()=>{const r=await run();assert.equal(r.posts.length,1);assert.equal(r.merges,0);assert.match(r.posts[0].body,/^@codex review\n/);assert.ok(r.posts[0].body.includes(method));});
test('old draft-toggle marker does not block user trigger',async()=>assert.equal((await run({comments:[request('github-actions[bot]',false)]})).posts.length,1));
test('successful request is not repeated',async()=>assert.equal((await run({comments:[request()]})).posts.length,0));
test('automated request for another SHA cannot suppress a backdated commit',async()=>{const previous=request();previous.body=previous.body.replace(sha,otherSha);assert.equal((await run({comments:[previous]})).posts.length,1);});
test('manual user request is not repeated',async()=>assert.equal((await run({comments:[{user:{login:'trebonaci'},body:'@codex review',created_at:old}]})).posts.length,0));
test('foreign request marker cannot suppress request',async()=>assert.equal((await run({comments:[request('outsider')]})).posts.length,1));
test('running exact SHA suppresses duplicate',async()=>assert.equal((await run({comments:[state('running')]})).posts.length,0));
test('running old SHA does not suppress current request',async()=>assert.equal((await run({comments:[state('running',otherSha)]})).posts.length,1));
test('completed exact SHA preserves normal merge gate',async()=>{const r=await run({comments:[state('completed')]});assert.equal(r.posts.length,0);assert.equal(r.merges,1);});
test('missing token fails visibly without writes',async()=>{const r=await run({noToken:true});assert.equal(r.posts.length,0);assert.equal(r.gets.length,0);assert.equal(r.failures.length,1);assert.equal(r.merges,0);});
test('expired token never posts',async()=>{const r=await run({authStatus:401});assert.equal(r.posts.length,0);assert.equal(r.failures.length,1);});
test('wrong identity never posts',async()=>{const r=await run({login:'other'});assert.equal(r.posts.length,0);assert.equal(r.failures.length,1);});
test('bot token never posts',async()=>{const r=await run({type:'Bot'});assert.equal(r.posts.length,0);assert.equal(r.failures.length,1);});
test('forbidden POST is not marked accepted',async()=>{const r=await run({postStatus:403});assert.equal(r.failures.length,1);assert.equal(r.notes.length,0);assert.equal(r.merges,0);});
test('head changed during authentication prevents request',async()=>assert.equal((await run({liveSha:otherSha})).posts.length,0));
test('escalation is preserved',async()=>{const r=await run({escalated:true});assert.equal(r.posts.length,0);assert.equal(r.merges,0);});
test('CI failure prevents request',async()=>assert.equal((await run({ci:'failure'})).posts.length,0));
test('protected files still require a human',async()=>{const r=await run({protected:true});assert.equal(r.posts.length,0);assert.equal(r.labels.length,1);});
test('watchdog accepts user requests and escalates absent acknowledgement',async()=>assert.equal((await run({watchdog:true,comments:[request()]})).labels.length,1));
test('watchdog ignores requests forged by outsiders',async()=>assert.equal((await run({watchdog:true,comments:[request('outsider')]})).labels.length,0));
test('watchdog preserves legacy request timers',async()=>assert.equal((await run({watchdog:true,comments:[request('github-actions[bot]',false)]})).labels.length,1));
for(const status of ['running','completed']) test('watchdog accepts '+status+' for exact SHA',async()=>assert.equal((await run({watchdog:true,comments:[request(),state(status)]})).labels.length,0));
test('watchdog rejects acknowledgement for a different SHA',async()=>assert.equal((await run({watchdog:true,comments:[request(),state('completed',otherSha)]})).labels.length,1));
test('uncertain network response is deduplicated by persisted comment on retry',async()=>{
  const first=await run({postThrows:true});assert.equal(first.posts.length,1);
  const second=await run({comments:[{user:{login:'trebonaci'},body:first.posts[0].body,created_at:new Date().toISOString()}]});assert.equal(second.posts.length,0);
});
(async()=>{for(const[name,fn]of tests){await fn();console.log('PASS '+name);}console.log(`${tests.length} checks passed; all provider operations mocked; no external requests.`);})();
