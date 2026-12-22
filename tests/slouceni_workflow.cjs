// Spustí skript ze slouceni.yml nad falešným GitHubem: node tests/slouceni_workflow.cjs
const fs = require('fs'), assert = require('assert');
const yml = fs.readFileSync(__dirname + '/../.github/workflows/slouceni.yml', 'utf8');
const skript = yml.split('script: |\n')[1].split('\n').map(r => r.replace(/^ {12}/, '')).join('\n');
const spust = new (Object.getPrototypeOf(async function () {}).constructor)('github', 'context', 'core', skript);
const SHA = 'a'.repeat(40), BOT = 'github-actions[bot]';
const pred = min => new Date(Date.now() - min * 60000).toISOString();
async function beh({komentare = [], ref = 'claude/1-x', autor = 'trebonaci', soubory = ['web/a.js'], mergeable = true, ci = 'success', stitky = ['ke-kontrole'], commitPred = 60, telo = 'Closes #3', otevrena = [], odmitne = false, udalost = 'workflow_dispatch'} = {}) {
  const akce = [], stavy = [].concat(mergeable);      // pole = postupné odpovědi GitHubu
  const pr = {number: 5, labels: stitky.map(name => ({name})), head: {ref, sha: SHA, repo: {full_name: 'o/r'}}, base: {ref: 'main', sha: 'b'.repeat(40)}, user: {login: autor}, body: telo, draft: false};
  const data = {list: [pr], listFiles: soubory.map(filename => ({filename})), listComments: komentare.map(([login, body, min = 5]) => ({user: {login}, body, created_at: pred(min)})), listReviews: [], listReviewComments: []};
  const rest = {
    pulls: {list: 'list', listFiles: 'listFiles', listReviews: 'listReviews', listReviewComments: 'listReviewComments', get: async () => ({data: {mergeable: stavy.length > 1 ? stavy.shift() : stavy[0]}}), merge: async () => { if (odmitne) throw new Error('Repository rule violations found\n\nRequired'); akce.push('merge'); }},
    issues: {listComments: 'listComments', listCommentsForRepo: async () => ({data: data.listComments}), addLabels: async x => akce.push('stitek ' + x.labels), createComment: async x => akce.push('komentar ' + x.body.slice(0, 22)), update: async () => akce.push('zavrit issue'), get: async x => ({data: {state: otevrena.includes(x.issue_number) ? 'open' : 'closed'}})},
    checks: {listForRef: async () => ({data: {check_runs: ci ? [{status: 'completed', conclusion: ci}] : []}})},
    repos: {getBranch: async () => ({data: {commit: {sha: 'b'.repeat(40)}}}), getCommit: async () => ({data: {author: {login: autor}, commit: {message: 'x', committer: {date: pred(commitPred)}}, files: soubory.map(filename => ({filename}))}})},
    actions: {createWorkflowDispatch: async x => akce.push('spustit ' + x.workflow_id), listWorkflowRunsForRepo: async () => ({data: {workflow_runs: []}})},
  };
  const github = {rest, paginate: async co => data[co], graphql: async () => ({repository: {pullRequest: {reviewThreads: {nodes: []}}}})};
  await spust(github, {repo: {owner: 'o', repo: 'r'}, eventName: udalost}, {info() {}, warning(t) { akce.push('varovani ' + t); }});
  return akce;
}
globalThis.setTimeout = f => { f(); };      // bez skutečného čekání
const posudek = (p01, sha = SHA) => [BOT, `<!-- posudek:v1 {"sha": "${sha}", "p01": ${p01}, "rozhodci": false} -->\nx`];
const zadost = min => [BOT, `<!-- posudek-zadost:${SHA}:${pred(min)} -->`];
const codex = (status, sha = SHA) => ['chatgpt-codex-connector[bot]', `<!-- codex-review-state:v1 {"code_review":{"commit_sha":"${sha}","status":"${status}"}} -->`];
(async () => {
  const ma = (x, ...co) => co.forEach(c => assert(x.some(a => a.startsWith(c)), `${c} chybí v ${JSON.stringify(x)}`));
  const nic = x => assert.deepStrictEqual(x, []);
  ma(await beh(), 'komentar <!-- posudek-zadost', 'spustit posudek.yml');
  const cervenaPred = min => [BOT, `<!-- cervena-ci:${pred(min)} -->`];
  const limit = min => [BOT, `<!-- ai-limit:${pred(-min)} -->`];
  nic(await beh({komentare: [zadost(100), limit(60)]}));                        // předplatné vyčerpané → čeká
  ma(await beh({komentare: [zadost(400), zadost(300), zadost(200), limit(-5)]}), 'spustit posudek.yml');   // pokusy před limitem se nepočítají
  nic(await beh({komentare: [[...posudek(1), 300], limit(60)]}));
  nic(await beh({komentare: [zadost(10)]}));                                   // posudek běží
  ma(await beh({komentare: [zadost(90)]}), 'spustit posudek.yml');              // nedoběhl → znovu
  ma(await beh({komentare: [zadost(300), zadost(200), zadost(90)]}), 'stitek potrebuje-cloveka');
  ma(await beh({komentare: [posudek(0)]}), 'merge', 'zavrit issue', 'spustit web.yml', 'spustit slouceni.yml', 'spustit fronta.yml');
  nic(await beh({komentare: [posudek(1)]}));
  const rozhodci = min => [BOT, `<!-- rozhodci-zadost:${SHA}:${pred(min)} -->`, min];
  ma(await beh({komentare: [[...posudek(1), 130]]}), 'spustit posudek.yml');     // oprava nedoběhla → rozhodčí
  nic(await beh({komentare: [[...posudek(1), 200], rozhodci(20)]}));
  ma(await beh({komentare: [[...posudek(1), 400], rozhodci(260), rozhodci(130)]}), 'stitek potrebuje-cloveka');
  ma(await beh({komentare: [posudek(1), posudek(0)]}), 'merge');                // rozhodčí přebil první posudek
  ma(await beh({komentare: [posudek(0, 'c'.repeat(40))]}), 'spustit posudek.yml');   // posudek jiného commitu neplatí
  ma(await beh({komentare: [['kdokoli', posudek(0)[1]]]}), 'spustit posudek.yml');   // ani od někoho jiného
  ma(await beh({komentare: [codex('completed')]}), 'merge');
  nic(await beh({komentare: [codex('running')], commitPred: 5}));
  ma(await beh({komentare: [codex('running')]}), 'spustit posudek.yml');        // Codex mlčí → nečeká se
  const data = {ref: 'claude/beh-2026-12-22', autor: BOT, soubory: ['data/smlouvy.json']};
  ma(await beh(data), 'merge', 'spustit web.yml', 'spustit komentare.yml');
  ma(await beh({...data, soubory: ['anotace/dodatky.yaml']}), 'spustit posudek.yml');
  ma(await beh({mergeable: false}), 'spustit dorovnani.yml');
  ma(await beh({mergeable: [null, null, false], ci: 'failure'}), 'komentar <!-- dorovnani:', 'spustit dorovnani.yml');   // #417
  ma(await beh({mergeable: null, komentare: [posudek(0)]}), 'merge');                                    // nedopočítáno → rozhodne GitHub
  assert.deepStrictEqual(await beh({komentare: [posudek(1)], udalost: 'schedule'}), ['spustit fronta.yml']);
  nic(await beh({mergeable: false, komentare: [[BOT, `<!-- dorovnani:${SHA}:${'b'.repeat(7)} -->`]]}));
  nic(await beh({ci: 'failure', komentare: [cervenaPred(100), limit(60), cervenaPred(100)]}));    // limit platí i pro opravy CI
  const cervena = min => [BOT, `<!-- cervena-ci:${pred(min)} -->`];
  ma(await beh({ci: 'failure', komentare: [posudek(0)]}), 'spustit dorovnani.yml');
  nic(await beh({ci: 'failure', komentare: [cervena(30)]}));
  ma(await beh({ci: 'failure', komentare: [cervena(100)]}), 'spustit posudek.yml');
  ma(await beh({ci: 'failure', komentare: [cervena(300), cervena(200), cervena(100)]}), 'stitek potrebuje-cloveka');
  nic(await beh({ci: 'failure', telo: 'Closes #3\nČeká na: #9', otevrena: [9]}));
  ma(await beh({ci: 'failure', telo: 'Closes #3\nČeká na: #9'}), 'spustit dorovnani.yml');
  ma(await beh({komentare: [[BOT, `<!-- oprava-ci:v1 {"sha": "${SHA}", "p01": 0} -->`]]}), 'spustit posudek.yml');   // oprava CI není posudek
  ma(await beh({ci: null}), 'spustit ci.yml');
  const selhalo = min => [BOT, `<!-- slouceni-selhalo:${SHA} -->`, min];
  ma(await beh({odmitne: true, komentare: [posudek(0)]}), 'varovani', 'spustit dorovnani.yml');
  assert.deepStrictEqual((await beh({odmitne: true, komentare: [posudek(0), selhalo(10)]})).length, 1);
  ma(await beh({odmitne: true, komentare: [posudek(0), selhalo(200), selhalo(100)]}), 'stitek potrebuje-cloveka');
  ma(await beh({soubory: ['.github/workflows/ci.yml'], komentare: [posudek(0)]}), 'stitek potrebuje-cloveka');
  console.log('slouceni.yml: v pořádku');
})().catch(e => { console.error(e); process.exit(1); });
