import {needle} from '../needle-api.js';
import {cohorts, patterns, selectFelt} from '../needle-state.js';
import {action} from '../needle-form.js';
import {can, esc, flash, tag} from '../ui.js';

const register = admin => `<form id="register-felt" class="order-slip"><h3>登记练习材料</h3>
  <label>毡片编号<input name="code" placeholder="F-13" required></label>
  <label>课目或班次<input name="lesson" required></label>
  <label>划线类型<select name="pattern"><option value="straight">直线</option><option value="curve">弧线</option></select></label>
  <label>用途<select name="cohort"><option value="exercise">练习</option>${admin ? '<option value="reference">基准</option>' : ''}</select></label>
  <label>目标节距 (mm)<input name="nominal_mm" type="number" min="1" max="20" step=".1" value="5" required></label>
  <button type="submit">登记毡片</button><p role="status" data-status hidden></p></form>`;

function feltLabels(rows) {
  return rows.map(row => `<article class="felt-label ${esc(row.cohort)}">
    <span class="felt-code">${esc(row.code)}</span><h3>${esc(row.lesson)}</h3>
    <p>${tag(cohorts[row.cohort])} ${patterns[row.pattern]} · 标距 ${esc(row.nominal_mm)} mm</p>
    <a href="#trace" data-felt="${esc(row.code)}">查看 ${row.needle_count} 处针脚 →</a>
  </article>`).join('') || '<p class="empty">先登记一块空白毡片以开始标注。</p>';
}

export async function felts(root) {
  root.innerHTML = `<h2>实训毡片</h2><p>记录供课堂使用的练习毡和已确认的基准毡。</p>
    <div class="workbench"><section id="felt-collection" aria-label="毡片清单"></section>
    ${can('operator','admin') ? register(can('admin')) : ''}</div>`;
  const collection = root.querySelector('#felt-collection');
  const load = async () => { collection.innerHTML = feltLabels(await needle.felts()); };
  await load();
  collection.onclick = event => {
    const link = event.target.closest('[data-felt]');
    if (link) selectFelt(link.dataset.felt);
  };
  const form = root.querySelector('form');
  action(form, async body => {
    await needle.registerFelt(body);
    await load();
    form.reset();
    flash(form, body.code + ' 已归入毡片台');
  });
}
