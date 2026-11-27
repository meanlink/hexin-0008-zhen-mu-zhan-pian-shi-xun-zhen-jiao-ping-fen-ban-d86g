import {needle} from '../needle-api.js';
import {disposition, options, selectFelt} from '../needle-state.js';
import {action} from '../needle-form.js';
import {can, esc, flash, tag} from '../ui.js';

function landscape(result) {
  if (!result.needles.length) return '<p class="empty">该毡片还没有针脚。先到坐标带录入量测。</p>';
  return `<h3>${esc(result.felt)} · 基准边界</h3>
    <p>${esc(result.reference_count)} 个正常标注共同确定边界。0 线左侧需要复核，过渡针保留记录。</p>
    <ol class="band">${result.needles.map(row => `<li>
      <strong>针 ${esc(row.ordinal)}</strong><div class="score-axis" aria-hidden="true"><span style="--at:${Math.min(95, Math.max(4, 50 + row.score * 65)).toFixed(2)}%"></span></div>
      <small>${row.score.toFixed(4)}</small>${tag(disposition[row.disposition], row.disposition)}
    </li>`).join('')}</ol>`;
}

export async function boundary(root) {
  const rows = (await needle.felts()).filter(row => row.cohort === 'exercise');
  root.innerHTML = `<h2>基准边界回看</h2><p>同线型基准拟合单类 SVM。每一条复练签都需要教师确认。</p>
    ${rows.length && can('operator','admin') ? `<form id="run-boundary" class="control-line">
      <label>练习毡片<select name="felt">${options(rows)}</select></label>
      <button type="submit">计算边界</button><p role="status" data-status hidden></p></form>` : ''}
    <section id="boundary-out" class="review-sheet"><p class="empty">选择已有量测的练习毡并运行计算。</p></section>`;
  const run = root.querySelector('#run-boundary');
  const output = root.querySelector('#boundary-out');
  action(run, async ({felt}) => {
    selectFelt(felt);
    const result = await needle.boundary(felt);
    const candidates = result.needles.filter(row => row.disposition === 'candidate');
    output.innerHTML = landscape(result);
    flash(run, '');
    if (!can('admin') || !candidates.length) return;
    output.insertAdjacentHTML('beforeend', `<form id="assign-slip" class="control-line">
      <label>复练针号<select name="ordinal">${candidates.map(row => '<option>' + esc(row.ordinal) + '</option>').join('')}</select></label>
      <label>下次课安排<input name="assignment" minlength="4" value="周三实训课补描一条" required></label>
      <button type="submit">签发复练</button><p role="status" data-status hidden></p></form>`);
    const form = output.querySelector('#assign-slip');
    action(form, async body => {
      const slip = await needle.issue({felt_code: felt, ordinal: Number(body.ordinal), assignment: body.assignment});
      flash(form, slip.felt_code + ' 第 ' + slip.ordinal + ' 针已签发复练');
    });
  });
}
