const $ = (s, r = document) => r.querySelector(s), view = $('#view');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const api = async (path, opts) => { const r = await fetch('/api' + path, opts); const b = await r.json().catch(() => ({})); if (!r.ok) throw new Error(Array.isArray(b.detail) ? b.detail.map(d => d.msg).join('; ') : (b.detail || r.statusText)); return b; };
const ago = ms => { if (!ms) return '—'; const m = Math.round((Date.now() - ms) / 60000); return m < 1 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' d ago'; };
const pill = s => `<span class="pill ${esc(s)}">${esc(s)}</span>`;
let timer;
function nav(k) { document.querySelectorAll('[data-nav]').forEach(a => a.classList.toggle('on', a.dataset.nav === k)); }
async function runs() {
  nav('runs');
  view.innerHTML = `<div class="head"><div><h1>Test generation runs</h1><p class="sub">AI-generated unit tests, validated on Databricks and published as pull requests.</p></div><a class="btn primary" href="#/new">+ New run</a></div><div id="body" class="sub">Loading…</div>`;
  const draw = async () => {
    try {
      const d = await api('/runs'), s = d.stats;
      $('#body').outerHTML = `<div id="body"><div class="stats">
        <div class="card stat"><span>Recent runs</span><b>${s.total}</b></div>
        <div class="card stat"><span>Pass rate</span><b>${s.pass_rate == null ? '—' : s.pass_rate + '%'}</b></div>
        <div class="card stat"><span>In progress</span><b>${s.running}</b></div></div>
        <div class="card table" style="margin-top:24px"><table><thead><tr><th>Target file</th><th>Repository</th><th>Status</th><th>Started</th></tr></thead><tbody>
        ${d.runs.map(r => `<tr class="row" onclick="location.hash='#/run/${r.run_id}'"><td>${esc(r.file_path || '(unknown)')}</td><td>${esc(r.repo_url.replace('https://github.com/', ''))}</td><td>${pill(r.status)}</td><td>${ago(r.start_time)}</td></tr>`).join('') || '<tr><td colspan="4">No runs yet. Start one with “New run”.</td></tr>'}
        </tbody></table></div></div>`;
    } catch (e) { $('#body').innerHTML = `<span class="err">${esc(e.message)}</span>`; }
  };
  await draw(); timer = setInterval(draw, 10000);
}
function newRun() {
  nav('new');
  view.innerHTML = `<div><h1>New test generation run</h1><p class="sub">Point the pipeline at a file. Agents analyze, write, validate, fix and open a pull request.</p></div>
  <div class="cols"><form class="card" id="f">
    <label>Repository URL<input name="repo_url" required placeholder="https://github.com/owner/repo"><small>Private repos are read via the aitestgen secret scope</small></label>
    <label>Branch<input name="branch" value="main"></label>
    <label>Target file path<input name="file_path" required placeholder="src/billing/invoice.py"><small>Relative to repository root</small></label>
    <label>Approver email<input name="approver" type="email" placeholder="dev-lead@example.com"></label>
    <p class="err" id="err"></p>
    <div><button class="btn primary" id="go">Start run</button> <a class="btn" href="#/">Cancel</a></div></form>
  <div class="card side-card"><b>What happens next</b>
  ${[['Analyzer','Reads the file, finds testable units and edge cases'],['Writer','Drafts tests with pytest'],['Validator','Runs the tests on Databricks compute'],['Fixer','Repairs failures, up to the attempt limit'],['Publisher','Pushes a branch and opens the PR']].map(([t, d], i) => `<div class="step"><i>${i + 1}</i><div><b>${t}</b><p>${d}</p></div></div>`).join('')}</div></div>`;
  $('#f').onsubmit = async e => {
    e.preventDefault(); $('#go').disabled = true; $('#err').textContent = '';
    try { const r = await api('/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.fromEntries(new FormData(e.target))) }); location.hash = '#/run/' + r.run_id; }
    catch (x) { $('#err').textContent = x.message; $('#go').disabled = false; }
  };
}
async function runDetail(id) {
  nav('runs');
  view.innerHTML = '<p class="sub">Loading…</p>';
  const draw = async () => {
    let r; try { r = await api('/runs/' + id); } catch (e) { view.innerHTML = `<a class="crumb" href="#/">‹ Runs</a><p class="err">${esc(e.message)}</p>`; return; }
    const live = r.status === 'Running' || r.status === 'Queued', rep = r.report;
    const steps = r.stages.map((s, i) => `<div class="st ${s.state}"><i>${s.state === 'done' ? '✓' : i + 1}</i><div><b>${s.name}</b><small>${s.state === 'skipped' ? 'not needed' : s.state}</small></div></div>${i < 4 ? `<div class="line ${s.state === 'done' ? 'done' : ''}"></div>` : ''}`).join('');
    view.innerHTML = `<div class="head"><div><a class="crumb" href="#/">‹ Runs / run_${r.run_id}</a><h1 style="font-size:26px;margin-top:6px">${esc(r.file_path)} ${pill(r.status)}</h1><p class="sub">${esc(r.repo_url.replace('https://github.com/', ''))} · ${esc(r.branch)} · started ${ago(r.start_time)}</p></div>
      <div>${live ? '<button class="btn" id="cx">Cancel run</button> ' : ''}${rep && rep.pr_url ? `<a class="btn primary" target="_blank" rel="noopener" href="${esc(rep.pr_url)}">Open pull request</a>` : ''}${r.url ? ` <a class="btn" target="_blank" rel="noopener" href="${esc(r.url)}">View in Databricks</a>` : ''}</div></div>
      <div class="card stepper">${steps}</div>
      <div class="cols"><div class="card kv"><b>Result</b>
        <div><span>Pipeline status</span><b>${esc(rep ? rep.status : r.status)}</b></div>
        <div><span>Tests passed</span><b>${rep ? (rep.passed ? 'Yes' : 'No') : '—'}</b></div>
        <div><span>Coverage</span><b>${rep && rep.coverage != null ? rep.coverage + '%' : '—'}</b></div>
        <div><span>Fix iterations</span><b>${rep ? rep.iterations : '—'}</b></div>
        <div><span>Approver</span><b>${esc(r.approver || '—')}</b></div>
        ${r.state_message ? `<div><span>Message</span><b>${esc(r.state_message)}</b></div>` : ''}</div>
      <div class="card side-card"><b>Agent log</b>${rep && rep.history.length ? `<pre>${esc(JSON.stringify(rep.history, null, 2))}</pre>` : '<p class="sub">Log appears when the job finishes.</p>'}</div></div>`;
    const cx = $('#cx'); if (cx) cx.onclick = async () => { cx.disabled = true; await api(`/runs/${id}/cancel`, { method: 'POST' }); draw(); };
    if (!live) clearInterval(timer);
  };
  await draw(); timer = setInterval(draw, 5000);
}
function route() {
  clearInterval(timer);
  const h = location.hash.slice(1) || '/', m = h.match(/^\/run\/(\d+)$/);
  if (m) runDetail(m[1]); else if (h === '/new') newRun(); else runs();
}
addEventListener('hashchange', route); route();
