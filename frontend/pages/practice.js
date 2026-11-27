import {needle} from '../needle-api.js';
import {options, slips} from '../needle-state.js';
import {action} from '../needle-form.js';
import {can, esc, flash, tag} from '../ui.js';

function verification(slip, felts) {
  const compatible = felts.filter(felt => felt.code !== slip.felt_code && felt.cohort === 'exercise' &&
    felt.pattern === slip.pattern && !felt.retired_at);
  if (!compatible.length) return '<p class="empty">先登记另一块同线型复练毡。</p>';
  return `<form data-felt="${esc(slip.felt_code)}" data-ordinal="${esc(slip.ordinal)}" class="verify-line">
    <label>复练毡<select name="followup_felt">${options(compatible)}</select></label>
    <label>复练针号<input type="number" name="followup_ordinal" min="1" max="100" value="1" required></label>
    <button type="submit">核销复练签</button><p role="status" data-status hidden></p></form>`;
}

export async function practice(root) {
  const felts = await needle.felts();
  root.innerHTML = `<h2>教学复练台</h2><p>授课时按复练签补测另一片同线型练习毡，再核销原记录。</p>
    <p data-status role="status" hidden></p><div id="slip-tray"></div>`;
  const tray = root.querySelector('#slip-tray');
  async function load() {
    const rows = await needle.slips();
    tray.innerHTML = rows.map(row => {
      const dead = row.active === false;
      const tone = dead ? 'invalidated' : row.state;
      return `<article class="practice-slip ${dead ? 'invalidated' : ''}">
        <header><strong>${esc(row.felt_code)} / 针 ${esc(row.ordinal)}</strong>${tag(slips[tone] ?? '已失效', tone)}</header>
        <h3>${esc(row.assignment)}</h3><p>${esc(row.lesson)} · 签发分数 ${row.score.toFixed(4)}</p>
        ${dead ? '<p class="pause-banner">该分数因基准毡停用已失效，不能核销；需按当前基准重新回看后签发。</p>' :
          row.state === 'verified' ? '<p>复练证据 ' + esc(row.followup_felt) + ' / 针 ' + esc(row.followup_ordinal) + '</p>' :
          (can('admin') ? verification(row, felts) : '')}</article>`;
    }).join('') || '<p class="empty">边界回看页签发的复练签会出现在这里。</p>';
    tray.querySelectorAll('form').forEach(form => action(form, async body => {
      const result = await needle.verify(form.dataset.felt, form.dataset.ordinal, body);
      felts.splice(0, felts.length, ...(await needle.felts()));
      await load();
      flash(root, result.felt_code + ' 已核销');
    }));
  }
  await load();
}
