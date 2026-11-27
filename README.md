# 针目 · 毡片实训针脚评分板

淮青职业教学中心的六人教学小组把合成毡片的标线、针脚量测、教师判断和课后复练排在同一张票据上。应用面向课堂材料模拟。

## 场景

以前用方格纸记录针号和偏移，以目视估算节距偏差，标了「过渡」的针容易被误记为缺陷，复练后也找不到原始针号。上游是教师标定的基准毡片与学生实训练习记录。工作台绘出坐标带、比较同线型边界，并把教师选中的针连到后续课。课后由教师核对另一块毡片复练结果。

| 角色 | 主要页面 | 权限 |
|---|---|---|
| 查阅 | 所有页面 | 查已保存的材料、标注和复练记录 |
| 操作员 | 材料、针脚坐标带、边界 | 登记练习毡与标注，提交回看计算 |
| 教师负责人 | 基准、复练签 | 也可登记和标定基准毡，签发及核销复练 |

## 工作剧本

1. 09:05 从 `class-a-felt-f11.csv` 的记录确认 F-11 为直线练习，标距 5 mm。
2. 09:12 标注第 2 针节距 8.2 mm、偏移 2 mm；第 3 针记为容许过渡。
3. 09:20 以 REF-L 的 10 个已确认针脚拟合边界并回看 F-11。
4. 09:23 确认第 2 针列入复练，第 3 针虽落在边界外仍保留过渡豁免。
5. 09:25 签发复练，约定周三实训补描。
6. 14:15 收到同为直线的 F-12，查看第 1 针及其边界状态。
7. 14:20 以 F-12 的第 1 针核销；提交异线型 F-21 或偏离边界的 F-12 第 3 针均被驳回。

## 计算口径

输入是针脚节距、离标线偏移、拉力和该毡片名义节距。将前两项转换为相对节距偏差及相对标线偏移，再和拉力一起做 z-score 标准化。同线型基准毡至少含 8 个教师确认正常的针脚，中心化特征矩阵秩至少为 2。采用 RBF 单类 SVM，`nu=0.15`，`gamma=scale`，输出逐针的有符号决策分数。分数小于 0 时纳入回看，标记为容许过渡的针脚单独处理。样本按毡片编号和针号排序，数据和依赖版本固定时结果可复现。签发与核销时对当前基准重算。

### 基准停用与回看中断

教师在基准边界页可将某块基准毡停用（`POST /felts/{code}/retire`）。停用是即时的：

- 该线型维护一个基准代次 `pattern_state.revision`。每次回看计算都固定在自己读到的代次上，发布结果时在行锁内复核代次；代次变了就丢弃这次分数、不写入任何可见结果。
- 停用与计算并发时，二者在代次行锁上串行。停用先提交，则晚到的旧分数被拒；旧分数先提交，则停用会把它标记为失效。晚算完的旧分数绝不显示，也不用于签发。
- 凡是用过该毡的既有回看记录（`boundary_runs`）与被其影响的复练签分数立即失效；`/practice` 列表以 `active=false` 标出，不能核销。
- 剩余基准不足以拟合（少于 8 针或秩不足）时，该线型回看与签发暂停：`GET /felts/reference/{pattern}` 返回 `paused=true`，新的回看与签发被拒；其他线型不受影响。
- 因停用中断的回看保留原任务号，进入 `waiting` 状态。基准补足（补标正常针脚或登记新基准毡）后自动恢复计算，结果仍交回原请求（同一 `job_id` 的 `/jobs/{id}` 最终返回 `done`）。


## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

网页 http://127.0.0.1:18347 ，FastAPI 文档 http://127.0.0.1:19347/docs ，MySQL 端口 17847。演示账号为 `viewer@demo.test`、`operator@demo.test` 与 `admin@demo.test`，密码均为 `Demo2026!`。

| 层 | 技术 |
|---|---|
| 浏览器 | 原生 HTML、CSS、ES modules、Canvas |
| API | Python 3.11、FastAPI、PyMySQL |
| 计算 | scikit-learn、NumPy |
| 数据 | MySQL 8、Redis 7 |
| 代理 | Nginx |

本地修改 `backend/needle/`、`backend/migrations/` 或 `frontend/pages/` 后执行 `docker compose up -d --build`。运行日志通过 `docker compose logs -f backend worker` 查看。Docker 栈包含 frontend、backend、worker、db、redis，卷持久化数据库、Redis 和共享产物。通过 `docker compose down` 停栈并保留数据。端口和本地凭据在 `.env.example`，`SEED_DEMO=false` 可阻止写入演示数据。

角色、任务状态枚举见 `backend/infra/roles.py` 和 `frontend/session.js`，线型、材料用途、针脚标注见 `backend/needle/measurements.py`、`backend/migrations/` 与 `frontend/needle-state.js`。评估结果和复练状态在 `boundary.py`、`practice.py` 及 `needle-state.js`。MIT，见 LICENSE。
