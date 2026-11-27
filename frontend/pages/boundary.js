import {needle} from '../needle-api.js';
import {disposition, options, patterns, selectFelt} from '../needle-state.js';
import {action} from '../needle-form.js';
import {can, esc, flash, tag} from '../ui.js';

const patternChoices = Object.keys(patterns);

function landscape(result) {
  if (!result.needles.length) return '<p class="empty">该毡片还没有针脚。先到坐标带录入量测。</p>';
  return `<h3>${esc(result.felt)} · 基准边界</h3>
    <p>${esc(result.reference_count)} 个正常标注共同确定边界。0 线左侧需要复核，过渡针保留记录。</p>
    <ol class="band">${result.needles.map(row => `<li>
      <strong>针 ${esc(row.ordinal)}</strong><div class="score-axis" aria-hidden="true"><span style="--at:${Math.min(95, Math.max(4, 50 + row.score * 65)).toFixed(2)}%"></span></div>
      <small>${row.score.toFixed(4)}</small>${tag(disposition[row.disposition], row.disposition)}
    </li>`).join('')}</ol>`;
}

function referenceBoard(status) {
  const felts = status.felts.map(row => `<li class="reference-row ${row.retired_at ? 'retired' : ''}">
    <span class="felt-code">${esc(row.code)}</span>
    <span>${esc(row.lesson)}</span>
    <small>${esc(row.needle_count)} 针</small>
    ${row.retired_at ? tag('已停用', 'retired') :
      (can('admin') ? `<button type="button" class="retire" data-retire="${esc(row.code)}">停用</button>` : '')}
  </li>`).join('');
  const pause = status.paused ?
    `<p class="pause-banner" role="status">${esc(patterns[status.pattern])}线型回看与签发已暂停：${esc(status.reason)}
      ${status.waiting_jobs.length ? `<br>${status.waiting_jobs.length} 次回看等待基准补足后自动继续。` : ''}</p>` :
    `<p class="ok-line">可用基准针脚 ${esc(status.usable_needles)} 个，回看与签发正常。</p>`;
  return `<section class="reference-panel ${status.paused ? 'paused' : ''}">
    <h3>${esc(patterns[status.pattern])}线型基准</h3>${pause}
    <ol class="reference-list">${felts || '<li class="empty">该线型还没有基准毡。</li>'}</ol>
    <p class="muted">停用后，用过该毡的分数立即失效，相关回看也不再显示或用于签发。</p>
  </section>`;
}

export async function boundary(root) {
  const rows = (await needle.felts()).filter(row => row.cohort === 'exercise');
  const statuses = {};
  const loadStatuses = async () => {
    for (const pattern of patternChoices) statuses[pattern] = await needle.reference(pattern);
  };
  await loadStatuses();
  root.innerHTML = `<h2>基准边界回看</h2><p>同线型基准拟合单类 SVM。每一条复练签都需要教师确认。</p>
    <p data-status role="status" hidden></p>
    ${can('admin') ? `<div class="reference-grid">${patternChoices.map(p => referenceBoard(statuses[p])).join('')}</div>` : ''}
    ${rows.length && can('operator','admin') ? `<form id="run-boundary" class="control-line">
      <label>练习毡片<select name="felt">${options(rows)}</select></label>
      <button type="submit">计算边界</button><p role="status" data-status hidden></p></form>` : ''}
    <section id="boundary-out" class="review-sheet"><p class="empty">选择已有量测的练习毡并运行计算。</p></section>`;
  const run = root.querySelector('#run-boundary');
  const output = root.querySelector('#boundary-out');
  const pageStatus = root.querySelector(':scope > [data-status]');

  function wireRetire() {
    root.querySelectorAll('[data-retire]').forEach(button => {
      if (button.dataset.wired) return;
      button.dataset.wired = '1';
      button.onclick = async () => {
        const code = button.dataset.retire;
        if (!confirm('停用基准毡 ' + code + '？用过它的分数会立即失效，相关回看也不再显示。')) return;
        button.disabled = true;
        try {
          const result = await needle.retire(code);
          await refresh();
          flash(pageStatus, code + ' 已停用：' + result.affected_jobs.length + ' 次回看分数失效' +
            (result.resumed_jobs.length ? '，' + result.resumed_jobs.length + ' 次回看因基准仍足够已自动恢复' : '') +
            '。该线型基准不足时回看与签发暂停。', 'ok');
        } catch (error) {
          button.disabled = false;
          flash(pageStatus, error.message, 'error');
        }
      };
    });
  }

  async function refresh() {
    await loadStatuses();
    const grid = root.querySelector('.reference-grid');
    if (grid) grid.innerHTML = patternChoices.map(p => referenceBoard(statuses[p])).join('');
    wireRetire();
    // Any resume/sign-off controls shown were fitted against the previous
    // reference generation; clear them so nothing stale can be acted on.
    output.innerHTML = '<p class="empty">基准已变动，请重新运行回看。</p>';
  }

  wireRetire();

  action(run, async ({felt}) => {
    selectFelt(felt);
    const strip = rows.find(row => row.code === felt);
    const status = statuses[strip?.pattern];
    if (status?.paused) throw new Error('该线型回看已暂停：' + status.reason + '。补足基准后自动恢复。');
    flash(run, '计算中…');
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
