import {api, pollJob} from './http.js';

const segment = code => encodeURIComponent(code);
const post = (path, body) => api(path, {method: 'POST', body});

export const needle = {
  felts: () => api('/felts'),
  registerFelt: body => post('/felts', body),
  readings: code => api('/felts/' + segment(code) + '/stitches'),
  mark: (code, body) => post('/felts/' + segment(code) + '/stitches', body),
  reference: pattern => api('/felts/reference/' + segment(pattern)),
  retire: code => post('/felts/' + segment(code) + '/retire', {}),
  async boundary(code) {
    const response = await post('/felts/' + segment(code) + '/boundary');
    return pollJob(response.job_id);
  },
  slips: () => api('/practice'),
  issue: body => post('/practice', body),
  verify: (code, ordinal, body) => post('/practice/' + segment(code) + '/' + ordinal + '/verify', body)
};
