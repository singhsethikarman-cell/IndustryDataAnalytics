/* Frontend: asks the API for numbers and draws them. If there is no server, it reads the saved files in data/ instead. */
const $ = s => document.querySelector(s);
const f1 = (x, d = 1) => Number(x).toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d});
const pc = (x, d = 0) => f1(x * 100, d) + '%';
const KEEP = {1: [1, 11, 12], 2: [4, 12, 13]};
const NAME = {m1: 'Machine 1', m2: 'Machine 2', m3: 'Machine 3', cb: 'Combiner', m4: 'Machine 4', m5: 'Machine 5'};
let live = true, seriesAll = null;

/* path like 'summary?tol=0.1' -> live URL 'api/summary?tol=0.1' (relative, so it works under any folder) or saved file 'data/summary_0.1.json' */
function staticName(path) {
  const [route, q] = path.split('?'), p = new URLSearchParams(q || '');
  if (route === 'summary' || route === 'actions') return route + '_' + p.get('tol') + '.json';
  if (route === 'efficiency') return 'efficiency_' + p.get('stage') + '_' + p.get('k') + '_' + p.get('tol') + '.json';
  return route + '.json';
}
async function api(path) {
  if (live) {
    try { const r = await fetch('api/' + path); if (r.ok && (r.headers.get('content-type') || '').includes('json')) return r.json(); } catch (e) {}
    live = false; $('#mode').textContent = 'Reading saved files (no server running).';
  }
  const r = await fetch('data/' + staticName(path));
  if (!r.ok) throw new Error('Could not load ' + path);
  return r.json();
}
const tbl = (head, rows) => '<table><tr>' + head.map(h => '<th>' + h + '</th>').join('') + '</tr>' + rows.map(r => '<tr>' + r.map(x => '<td>' + x + '</td>').join('') + '</tr>').join('') + '</table>';
const cls3 = v => v >= 0.7 ? 'ok' : v >= 0.4 ? 'warn' : 'bad', lab3 = v => v >= 0.7 ? 'good' : v >= 0.4 ? 'so-so' : 'poor';
const tx = (x, y, t, a) => '<text x="' + x + '" y="' + y + '" text-anchor="' + (a || 'middle') + '" font-size="12" fill="#333">' + t + '</text>';
const svg = (W, H, label, inner) => '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" style="max-width:720px;font-family:inherit" role="img" aria-label="' + label + '">' + inner + '</svg>';

function kpis(S) {
  const k = S.kpi, c = (l, v, d) => '<div class="kpi"><span class="l">' + l + '</span><div class="v">' + v + '</div><div class="d">' + d + '</div></div>';
  $('#kpis').innerHTML = c('Stage 1 on target', pc(k.stage1), 'average of 3 outputs') + c('Stage 2 on target', pc(k.stage2), 'average of 3 outputs')
    + c('Easiest to predict', 'R² ' + f1(k.best_r2, 2), 'Stage 1, measurement ' + k.best_k) + c('Machine that matters most', k.top_machine, pc(k.top_share) + ' of Stage 1');
}
function flow(S) {
  const i1 = S.model[1].influence, i2 = S.model[2].influence, k = S.kpi;
  const node = (id, inf) => '<div class="fnode"><b>' + NAME[id] + '</b><span>matters ' + pc(inf[id] || 0) + '</span></div>';
  const chk = (st, v) => '<div class="fnode"><b>Stage ' + st + ' check</b><span><i class="dot ' + cls3(v) + '"></i>' + pc(v) + ' on target (' + lab3(v) + ')</span></div>', ar = '<div class="farrow">→</div>';
  $('#flow').innerHTML = '<div class="fnode"><b>Raw material</b><span>goes in</span></div>' + ar + '<div class="fpar">' + node('m1', i1) + node('m2', i1) + node('m3', i1) + '</div>' + ar + node('cb', i1) + ar + chk(1, k.stage1) + ar + node('m4', i2) + ar + node('m5', i2) + ar + chk(2, k.stage2);
}
function measures(S) {
  const rows = [];
  [1, 2].forEach(st => S.measures[st].forEach((m, j) => rows.push(['Stage ' + st, 'Measurement ' + m.k, f1(m.sp), f1(m.mean), pc(m.within), f1(S.model[st].r2[j], 2)])));
  $('#mtable').innerHTML = tbl(['Stage', 'Output', 'Target', 'Average', 'On target', 'R² (model)'], rows);
}
function actions(A) { $('#actions').innerHTML = tbl(['Issue', 'What we see', 'What to do'], A.map(a => [a.issue, a.evidence, a.action])); }

function blockPlot(e) {
  const bl = e.blocks, W = 640, H = 250, L = 48, R = 8, T = 10, B = 34, y = u => T + (H - T - B) * (1 - u), bw = (W - L - R) / bl.length;
  let g = '';
  [0, .5, 1].forEach(f => g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(f) + '" y2="' + y(f) + '" stroke="var(--grid)"/>' + tx(L - 6, y(f) + 4, pc(f), 'end'));
  bl.forEach((b, i) => g += '<rect x="' + (L + i * bw + 1).toFixed(1) + '" y="' + y(b.share).toFixed(1) + '" width="' + Math.max(1, bw - 2).toFixed(1) + '" height="' + Math.max(0, y(0) - y(b.share)).toFixed(1) + '" fill="' + (b.share >= .7 ? 'var(--good)' : b.share >= .4 ? 'var(--warn)' : 'var(--bad)') + '"><title>Minutes ' + b.start + ' to ' + (b.start + 10) + ': ' + pc(b.share) + ' on target</title></rect>');
  g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(e.share) + '" y2="' + y(e.share) + '" stroke="#000" stroke-dasharray="5 4"/>' + tx(W - R, y(e.share) - 5, 'average ' + pc(e.share), 'end');
  for (let i = 0; i < bl.length; i += 4) g += tx(L + i * bw + bw / 2, H - 16, bl[i].start);
  g += tx(W / 2, H - 4, 'minutes from start (1 bar = 10 minutes; green 70%+, amber 40 to 70%, red under 40%)');
  return svg(W, H, 'Share of time on target in each 10 minutes', g);
}
function linePlot(xs, ys, sp, tol, xlabel) {
  const lo0 = Math.min(...ys, ...(sp == null ? [] : [sp * (1 - tol)])), hi0 = Math.max(...ys, ...(sp == null ? [] : [sp * (1 + tol)])), pad = (hi0 - lo0) * 0.08 || 1, lo = lo0 - pad, hi = hi0 + pad;
  const W = 640, H = 250, L = 48, R = 8, T = 10, B = 34, last = xs[xs.length - 1] || 1, x = v => L + v / last * (W - L - R), y = v => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  let g = '';
  if (sp != null) g += '<rect x="' + L + '" y="' + y(sp * (1 + tol)) + '" width="' + (W - L - R) + '" height="' + (y(sp * (1 - tol)) - y(sp * (1 + tol))) + '" fill="var(--good)" opacity=".22"/>';
  [0, .5, 1].forEach(f => { const v = lo + (hi - lo) * f; g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '" stroke="var(--grid)"/>' + tx(L - 6, y(v) + 4, f1(Math.abs(v) < 0.05 ? 0 : v, 1), 'end'); });
  for (let m = 0; m <= last; m += 60) g += tx(x(m), H - 16, m);
  g += tx(W / 2, H - 4, xlabel);
  if (sp != null) g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(sp) + '" y2="' + y(sp) + '" stroke="#000" stroke-dasharray="5 4"/>';
  g += '<polyline fill="none" stroke="var(--s1)" stroke-width="1.8" points="' + xs.map((v, i) => x(v).toFixed(1) + ',' + y(ys[i]).toFixed(1)).join(' ') + '"/>';
  return svg(W, H, 'Line chart', g);
}

async function drawEfficiency() {
  const st = +$('#es').value, k = +$('#ek').value, tol = +$('#tol').value;
  const e = await api('efficiency?stage=' + st + '&k=' + k + '&tol=' + tol);
  if (e.flat) {
    $('#plot').innerHTML = linePlot(e.level.x, e.level.y, e.sp, tol, 'minutes from start (green band = allowed range, dashed = target)');
    $('#plotnote').textContent = 'This output is hardly ever on target, so every bar would be zero. So here is the output itself (1-minute averages) against its target (dashed line) and the allowed range (green band).';
  } else {
    $('#plot').innerHTML = blockPlot(e);
    $('#plotnote').textContent = 'Each bar is 10 minutes of the run. Bar height is how much of those 10 minutes the output was on target. That is the efficiency. Short bars are the bad stretches. The dashed line is the average for the whole run.';
  }
  $('#etable').innerHTML = tbl(['Metric', 'Result', 'What it means'], [
    ['Efficiency (on target, within ' + pc(tol) + ')', pc(e.share), 'Share of the run it stayed inside the allowed range.'],
    ['How far off target, on average', pc(e.miss, 1) + ' of target', 'Average gap between the output and its target.'],
    ['Best 10 minutes', 'Minutes ' + e.best.start + ' to ' + (e.best.start + 10) + ': ' + pc(e.best.share), 'The best stretch.'],
    ['Worst 10 minutes', 'Minutes ' + e.worst.start + ' to ' + (e.worst.start + 10) + ': ' + pc(e.worst.share), 'Look here first.'],
    ['How well machine data predicts it (R²)', f1(e.r2, 2), '0 means the machine data tells us nothing about this output.'],
    ['Better than just guessing', pc(Math.max(0, e.cut)), 'How much smaller the average miss is than guessing the average (test rows only).']]);
}
function fillK() { $('#ek').innerHTML = KEEP[+$('#es').value].map(k => '<option value="' + k + '">Measurement ' + k + '</option>').join(''); }

async function drawColumn() {
  const name = $('#col').value;
  let ys;
  if (live) ys = (await api('series?column=' + encodeURIComponent(name) + '&step=60')).values;
  else { if (!seriesAll) seriesAll = await (await fetch('data/series.json')).json(); ys = seriesAll[name]; }
  $('#colplot').innerHTML = linePlot(ys.map((_, i) => i), ys, null, 0, 'minutes from start');
}

async function refresh() {
  const tol = +$('#tol').value;
  try {
    const [S, A] = await Promise.all([api('summary?tol=' + tol), api('actions?tol=' + tol)]);
    kpis(S); flow(S); measures(S); actions(A); await drawEfficiency();
    $('#msg').innerHTML = '';
  } catch (err) { $('#msg').innerHTML = '<p class="err">Could not load the data: ' + err.message + '</p>'; }
}
async function start() {
  try { const h = await fetch('api/health'); live = h.ok && (h.headers.get('content-type') || '').includes('json'); } catch (e) { live = false; }   /* one check: is there a server? */
  if (!live) {
    $('#mode').textContent = 'Reading saved files (no server running).';
    try { const sn = await (await fetch('data/snapshot.json')).json(); if (sn.generated) $('#mode').textContent = 'Numbers worked out by the Python code (backend/linelab) on ' + sn.generated + '.'; } catch (e) {}
  }
  fillK();
  $('#tol').onchange = refresh; $('#es').onchange = () => { fillK(); drawEfficiency(); }; $('#ek').onchange = drawEfficiency; $('#col').onchange = drawColumn;
  await refresh();
  try {
    const cols = await api('columns');
    $('#col').innerHTML = cols.map(c => '<option value="' + c.name + '">' + c.name + '</option>').join('');
    $('#col').value = 'Stage1.Output.Measurement1.U.Actual'; await drawColumn();
  } catch (err) { $('#colplot').innerHTML = '<p class="err">Could not load the column list: ' + err.message + '</p>'; }
  if (live) $('#mode').textContent = 'Reading from the live API.';
}
start();
