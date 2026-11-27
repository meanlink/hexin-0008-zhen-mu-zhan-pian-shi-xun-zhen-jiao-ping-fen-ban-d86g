import {identity} from './session.js';

export async function api(path, options = {}) {
  const {body, ...init} = options;
  const token = identity()?.token;
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', 'Bearer ' + token);
  if (body !== undefined) headers.set('Content-Type', 'application/json');
  const result = await fetch('/api' + path, {
    ...init, headers, body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await result.json();
  if (!result.ok) {
    const detail = Array.isArray(data.detail) ?
      data.detail.map(item => item.loc?.join('.') + ' ' + item.msg).join('，') : data.detail;
    const error = new Error(detail || '操作失败');
    error.status = result.status;
    throw error;
  }
  return data;
}

// Poll until the job settles. A job waiting for its pattern's reference set keeps
// the same id and is resumed server-side, so we keep polling: the eventual result
// still belongs to this request. Once an old score is invalidated we surface it
// rather than pretending to finish.
export async function pollJob(id, onState = () => {}) {
  for (let attempt = 0; attempt < 1200; attempt += 1) {
    const job = await api('/jobs/' + encodeURIComponent(id));
    onState(job);
    if (job.status === 'done') return job.result;
    if (job.status === 'failed') throw new Error(job.error || '模型计算失败');
    if (job.status === 'invalidated') throw new Error(job.error || '所用基准毡已停用，该次回看分数失效');
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error('计算仍在运行，请稍后查看');
}
