import {felts} from './pages/felts.js';
import {trace} from './pages/trace.js';
import {boundary} from './pages/boundary.js';
import {practice} from './pages/practice.js';

export default {
  title: '针目 · 毡片实训针脚评分板',
  subtitle: '淮青职业教学中心',
  pages: [
    {id: 'felts', title: '实训毡片', render: felts},
    {id: 'trace', title: '针脚坐标带', render: trace},
    {id: 'boundary', title: '基准边界', render: boundary},
    {id: 'practice', title: '复练签', render: practice}
  ]
};
