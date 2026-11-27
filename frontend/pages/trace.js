import {needle} from '../needle-api.js';
import {cohorts, labels, options, selectFelt} from '../needle-state.js';
import {action} from '../needle-form.js';
import {drawTrace} from '../thread-map.js';
import {can, esc, flash, table, tag} from '../ui.js';

function stitchForm(strip, count) {
  if (!can('operator','admin') || (strip.cohort === 'reference' && !can('admin'))) return '';
  if (strip.retired_at) return '<p class="empty">该基准毡已停用，不能再补标或参与拟合。</p>';
  return `<form id="mark-needle" class="order-slip">
    <h3>添加针脚标注</h3>
    <label>针号<input name="ordinal" type="number" min="1" max="100" value="${Math.min(100, count + 1)}" required></label>
    <label>实测节距 mm<input name="pitch_mm" type="number" min=".1" max="35" step=".01" value="${esc(strip.nominal_mm)}" required></label>
    <label>离线偏移 mm<input name="offset_mm" type="number" min="-20" max="20" step=".01" value="0" required></label>
    <label>线段拉力 N<input name="tension_n" type="number" min=".01" max="10" step=".01" value="1" required></label>
    <label>人工标记<select name="label">${strip.cohort === 'reference' ? '<option value="normal">确认正常</option>' :
      '<option value="unchecked">待回看</option><option value="transition">容许过渡</option>'}</select></label>
    <button type="submit">写入针脚</button><p role="status" data-status hidden></p>
  </form>`;
}

export async function trace(root) {
  const rows = await needle.felts();
  root.innerHTML = `<h2>针脚坐标带</h2><p>针号按实测间距排开，基准线和偏移方向用于课堂复盘。</p>
    <label class="felt-pick">选择毡片<select id="trace-select">${options(rows)}</select></label>
    <section id="trace-sheet"></section>`;
  const picker = root.querySelector('#trace-select');
  const sheet = root.querySelector('#trace-sheet');

  async function load(message) {
    const {felt, stitches} = await needle.readings(picker.value);
    const next = stitches.length ? stitches[stitches.length - 1].ordinal : 0;
    sheet.innerHTML = `<div class="workbench">
      <div><div class="trace-board"><h3>${esc(felt.code)} · ${esc(felt.lesson)}</h3>${tag(cohorts[felt.cohort])}
        ${felt.retired_at ? tag('已停用', 'retired') : ''}
        <canvas id="needle-map" width="900" height="178" aria-label="针脚坐标带"></canvas></div>
        ${table(['针号','节距 mm','偏移 mm','拉力 N','标注'],stitches.map(row => [row.ordinal, row.pitch_mm, row.offset_mm,
          row.tension_n, labels[row.label]]))}</div>${stitchForm(felt, next)}</div>`;
    drawTrace(sheet.querySelector('canvas'), stitches, felt.pattern);
    const form = sheet.querySelector('form');
    if (message && form) flash(form, message);
    action(form, async body => {
      const result = await needle.mark(felt.code, body);
      const resumed = result.resumed_jobs?.length;
      await load('第 ' + body.ordinal + ' 针已登记' + (resumed ? '，' + resumed + ' 次待恢复回看已自动继续' : ''));
    });
  }
  if (!rows.length) { sheet.innerHTML = '<p class="empty">到实训毡片页登记第一块毡，再回来标注。</p>'; return; }
  picker.onchange = async () => {
    selectFelt(picker.value);
    try { await load(); } catch (error) { sheet.textContent = error.message; }
  };
  await load();
}
