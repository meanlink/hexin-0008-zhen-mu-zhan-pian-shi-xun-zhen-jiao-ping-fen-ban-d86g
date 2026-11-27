import {esc} from './ui.js';

export const patterns = Object.freeze({straight: '直线', curve: '弧线'});
export const cohorts = Object.freeze({reference: '基准', exercise: '练习'});
export const labels = Object.freeze({normal: '确认正常', unchecked: '待回看', transition: '容许过渡'});
export const disposition = Object.freeze({exempt: '过渡豁免', candidate: '建议回看', usual: '边界以内'});
export const slips = Object.freeze({assigned: '待复练', verified: '已核销', invalidated: '分数失效'});
let current = 'F-11';

export function selectFelt(code) { current = code; }
export function activeFelt() { return current; }

export function options(rows, selected = current) {
  return rows.map(row => '<option value="' + esc(row.code) + '"' + (row.code === selected ? ' selected' : '') +
    '>' + esc(row.code + ' / ' + row.lesson) + '</option>').join('');
}
