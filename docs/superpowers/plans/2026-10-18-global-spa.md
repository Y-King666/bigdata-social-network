# 全局 SPA 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把左侧 9 个页面从 Streamlit 迁到 127.0.0.1:8601 的轻量 SPA，历史页用 Python JSON 服务 + 本地 Plotly，监测页用浅色 Canvas 实时大屏。

**Architecture:** 原生 HTML/CSS/ES Modules 前端，History API 路由；Python 标准库 ThreadingHTTPServer 提供静态文件、历史 JSON 与原有实时接口；历史数据层读预计算 Parquet/CSV，图索引用 SciPy/NumPy 后台单飞预热。Streamlit 退出界面入口。

**Tech Stack:** Python 3.14（pandas/pyarrow/scipy）、原生 JavaScript、Plotly.js 本地文件、Canvas；无新增依赖。

**Spec:** `docs/superpowers/specs/2026-10-18-global-spa-design.md`

## Global Constraints

- 8601 是唯一界面入口；不再启动 Streamlit 8501。
- 不新增 Python/JavaScript 第三方依赖；Plotly.js 使用 `.venv/Lib/site-packages/plotly/package_data/plotly.min.js`。
- 视觉令牌沿用 `app/common.py`：主色 #C0392B、深蓝 #1F3A5F、金 #E8A33D、灰 #6B7280、正 #2E8B57、中 #9AA5B1；页面底 #F0F2F6、卡片白、侧栏 #F5F7FA、线 #E3E8EF、正文 #374151；4px 圆角，禁止发光/霓虹/玻璃/重渐变。
- 所有历史接口成功直接返回页面对象；错误 `{ok:false,error}`；图预热 202 `{ok:false,status:"warming",retry_after:1}`。
- 不修改数据生产链路与 `stream/20_stream_job.py` 的聚合口径。
- JSON 不允许 NaN/Infinity；日期 `YYYY-MM-DD`；比率小数 0~1。
- 监测页重置后全部归零、空坐标轴，从 2020-01-22 00:00:00 重新生长；销毁页面时必须停止 RAF/interval/observer/请求。
- 1920×1080 与 1440×900 不出现横向滚动或遮挡。

## Review Focus

- 快速切页时旧页请求/动画不得覆盖新页或继续占用 CPU（AbortController + destroy）。
- 图索引首次构建时关系/模拟不得报 500 或卡死 8 秒（202 轮询）。
- 重置后旧 run_id 的快照必须被丢弃，不能先闪回旧数据。
- 浅色大屏在 1440×900 下表格/排行榜不得溢出或行高塌陷。
- 历史 KPI 必须与 Streamlit 旧页基准一致，不能把画像表节点数与图索引节点数混用。

---

### Task 1: 后端历史数据层与路由

**Files:**
- Create: `dashboard/paths.py`, `dashboard/history.py`, `dashboard/graph.py`, `scripts/check_api.py`
- Modify: `dashboard/server.py`

**Interfaces:**
- `history.overview() -> dict`；`history.geo() -> dict`；`history.topics()`；`history.topic_daily(topic)`；`history.cascade()`；`history.cascade_growth(orig_id)`；`history.influence()`；`history.community(cid)`；`history.profile(uid)`。
- `graph.ready: bool`、`graph.building: bool`、`graph.start_warmup()`、`graph.relations(a,b)`、`graph.simulate(seed,prob,rounds)`、`graph.sensitivity(...)`、`graph.probe(...)`。
- `server` 注册 `/api/overview` 等路由；未知 `/api/*` 404 JSON；SPA 路径回退 index.html。

- [ ] **Step 1:** 实现 paths/history 的 parquet/csv 读取与页面聚合，KPI 与设计基准数字对齐。
- [ ] **Step 2:** 实现 graph 的边表去重、CSR、最短路径、一跳邻居、独立级联、单飞预热。
- [ ] **Step 3:** 在 server 中接入 GET 路由、400/404/202 与 health 字段；保持 POST body 消费。
- [ ] **Step 4:** 写 `scripts/check_api.py`，覆盖 9 初始接口 + 6 子接口、默认参数、字段与无 NaN。
- [ ] **Step 5:** 启动/重启 dashboard，运行 check_api；失败逐项修到通过。

### Task 2: SPA 壳与数据概览

**Files:**
- Create: `dashboard/web/index.html`, `dashboard/web/style.css`, `dashboard/web/js/{app,api,format,charts}.js`, `dashboard/web/js/pages/overview.js`
- Create: `dashboard/web/vendor/plotly.min.js`（复制）

**Interfaces:**
- `mount(root, ctx) -> destroy`；`ctx={api,charts,format,navigate}`。
- `api.get(path, params, {timeout, signal})` 支持 202 轮询；`charts.ensurePlotly()` 懒加载。

- [ ] **Step 1:** 建壳、导航、路由、骨架、错误条、Plotly 懒加载。
- [ ] **Step 2:** 概览页 KPI/每日图/清单/四层卡片；实现 `destroy`。
- [ ] **Step 3:** 验证 1920/1440 截图、深链 `/overview`、前进后退不刷新。

### Task 3: 空间热点与热点话题

**Files:**
- Create: `dashboard/web/js/pages/{geo,topics}.js`

- [ ] **Step 1:** 空间页地图（posts>=500）、省份 Top15、占比折线多选与封城带。
- [ ] **Step 2:** 话题页 Top20、单话题切换、热搜散点 scattergl、两张表。
- [ ] **Step 3:** 接口联动与空态、销毁 Plotly；截图核对。

### Task 4: 传播分析、影响力与社区

**Files:**
- Create: `dashboard/web/js/pages/{cascade,influence}.js`

- [ ] **Step 1:** 级联页 11 区间分布、单条逐小时、Top20 表、两张情感图。
- [ ] **Step 2:** 影响力页散点抽样、社区 Top20、社区画像切换。
- [ ] **Step 3:** 验证默认项、子接口与图表高度；截图。

### Task 5: 画像、关系、模拟

**Files:**
- Create: `dashboard/web/js/pages/{profile,relations,simulate}.js`

- [ ] **Step 1:** 画像输入/默认 id、画像与图指标、双向表、invalid 空态。
- [ ] **Step 2:** 关系默认 Top6 第 1/4、路径表/方向/一跳邻居、4 种状态文案。
- [ ] **Step 3:** 模拟首包 + sensitivity/probe 并行子图、起点/概率/轮数控件。
- [ ] **Step 4:** 图 202 轮询、30 秒超时、重试；截图。

### Task 6: 浅色监测大屏模块化

**Files:**
- Create: `dashboard/web/js/pages/live.js`
- Modify: `dashboard/server.py`（reset 返回 run_id/start_ts，删除 ack 文件）
- Move: 旧 `dashboard/web/app.js` 中 Canvas/Ranker/表逻辑进 live.js；旧三件套归档到 `dashboard/web/_legacy/`

- [ ] **Step 1:** 把旧 app.js 移植为模块，先保持数据/动画逻辑，改浅色令牌与流式网格。
- [ ] **Step 2:** 页头控件、4 KPI、60 秒图、情感堆叠、Top10×2、17 行表、告警条。
- [ ] **Step 3:** 重置状态机与 `start_ts`、全屏、1x/10x/暂停；destroy 清理。
- [ ] **Step 4:** 1920/1440 截图；验证重置归零、空轴、逐秒、排名挤压、表格滑动。

### Task 7: 启动与退役 Streamlit

**Files:**
- Modify: `stream/start_all.ps1`, `app/views/live.py`（若仍被引用）
- Create: `docs/superpowers/notes/2026-10-18-spa-cutover.md`

- [ ] **Step 1:** 启动脚本只起 stream job、replay、dashboard；等待 health；打开 8601。
- [ ] **Step 2:** 停掉旧 8501 进程与旧 dashboard 进程，重启新 dashboard。
- [ ] **Step 3:** 文档注明 9 页入口与 Streamlit 退役；保留 app/ 源文件作参考。

### Task 8: 端到端验收

- [ ] **Step 1:** 运行 check_api 全绿；确认无 NaN/202 超时。
- [ ] **Step 2:** 浏览器逐页检查 9 路由、控制台无 error、深链/前进后退/切页不刷新。
- [ ] **Step 3:** 监测 1x/10x/暂停/重置/告警确认/全屏；记录最终截图。
- [ ] **Step 4:** 确认 start_all 不启动 8501；给出最终交付说明。
