# 全局前后端重构设计：轻量 SPA + Python 数据服务

- 日期：2026-10-18
- 状态：待用户批准，批准前不进入实现
- 范围：左侧导航的全部 9 个页面，以及 8601 的唯一入口
- 关联需求：m00698（全局前后端、原系统风格、监测大屏改亮色）、m00711（Streamlit 首开与跳转慢）、m00715（确认范围）

## 1. 背景与目标

现状是 Streamlit 多页应用：每次打开链接、切页或改控件都会建立新的脚本运行、重新执行页面逻辑；首次打开尤其慢。监测大屏已经改成独立的 8601 前端，但视觉是暗色固定舞台，和 Streamlit 的浅色界面形成明显反差。

本次改造把界面层整体从 Streamlit 迁移到浏览器端单页应用（SPA），Python 只做数据读取、聚合与图算法，返回 JSON。目标不是换一套炫技视觉，而是解决三类问题：

1. **打开和切页慢**：首屏只加载壳、样式和当前页数据；切页走前端路由，不重新执行 Python 页面脚本。
2. **视觉割裂**：所有页面共用原系统的浅色视觉语言，监测大屏也纳入同一个壳，不再嵌套一个暗色 1920 舞台。
3. **大屏的真实实时体验**：保留逐秒数据、连续动画、重置归零、排行榜挤压排斥效果，同时把大屏从“独立演示页”变成系统内的一个页面。

### 1.1 成功标准

- 打开 8601 首屏先出现导航与页面骨架，不再出现 Streamlit 的整页加载。
- 概览、空间、话题、传播、影响力、画像、关系、模拟、监测大屏 9 个页面功能完整，都能从左侧导航进入。
- 页面切换不重新加载整个文档；只请求当前页所需 JSON。
- 监测大屏在 1x/2x/5x/10x 下逐秒推进；重置后全部归零、坐标轴为空、从 2020-01-22 00:00:00 重新开始；排行榜和表格动画连续。
- 1920×1080 与 1440×900 下不出现内容溢出、遮挡、横向滚动。
- 视觉不使用霓虹、发光、玻璃拟态、重渐变或大面积圆角；和原系统白底、浅灰侧栏、深蓝标题、红色竖线一致。
- 最终启动脚本只启动 8601 大屏与分析后端，不再启动 Streamlit 界面。

### 1.2 非目标

- 不改变数据生产链路：Spark Structured Streaming、逐秒回放、情感词典打分、Louvain/Leiden、PageRank 的计算口径保持不变。
- 不新增 Python/JavaScript 第三方依赖；Plotly.js 使用已安装包内的本地文件。
- 不做登录、权限、多人协作、云端部署；服务仍只监听 127.0.0.1。
- 不追求和 Streamlit 像素级一致；保留信息架构、图表含义、分析结论文案和交互选项。
- 不在本次重写历史分析的数据文件或重新训练模型。

## 2. 方案总览

```
浏览器（8601）
  index.html + style.css + app.js
    ├─ 左侧导航 / 页面标题 / 路由
    ├─ 页面模块（按需 import）
    │    overview / geo / topics / cascade / influence
    │    profile / relations / simulate / live
    ├─ 图表层：Plotly.js（历史页，懒加载）
    └─ 动画层：Canvas + CSS transform（监测大屏）
          │  GET JSON / POST 控制
          ▼
Python ThreadingHTTPServer（127.0.0.1:8601）
  ├─ /api/overview、/api/geo、/api/topics ...
  ├─ /api/snapshot、/api/control、/api/reset、/api/ack（沿用）
  ├─ history.py：Parquet/CSV 读取、缓存、页面级聚合
  └─ graph.py：转发图索引、最短路径、独立级联模拟
          │
          ▼
data/ 与 output/ 下的预计算 Parquet/CSV；stream/hot 的实时快照
```

### 2.1 关键决策

| 决策 | 选择 | 原因 |
| --- | --- | --- |
| 前端形态 | 原生 HTML/CSS/ES Modules，无构建步骤 | 当前项目是无打包工具的 Python 仓库；引入 Node/Vite 会增加部署复杂度。浏览器原生模块足够支撑 9 个页面。 |
| 图表 | 历史页用本地 Plotly.js；监测页保留 Canvas | 历史页已有 Plotly 图表语义和交互；监测页需要 60fps 连续动画，Canvas 更合适。 |
| 路由 | History API 路径路由（/overview、/live 等） | 保持现有 /live 链接可用；服务端对 SPA 路由回退到 index.html。 |
| 数据接口 | 一页一个初始 JSON，选择项用独立子接口 | 避免每页多次往返；首屏只取当前页。 |
| 数据缓存 | 进程内 DataFrame 缓存 + 页面级 lru_cache + 图索引常驻 | 历史数据是静态的；重复读取 40M 行没有意义。 |
| 图索引 | 启动后后台预热，首次图请求等待同一个 Future | 2.34M 节点/3.26M 边构建需要时间，不能阻塞整个服务启动。 |
| 大屏主题 | 先做浅色；投屏对比度不达标才退回克制的深色变体 | 用户明确要求先试亮色，并允许不合适时保持暗色。 |

## 3. 视觉系统

### 3.1 设计令牌

沿用 app/common.py 的色板，不另造颜色：

- 主色：`#C0392B`（标题底线、强调、负面）
- 深蓝：`#1F3A5F`（页面标题、主柱、主文字）
- 金色：`#E8A33D`（提示、封城区间、Top1）
- 灰：`#6B7280`（说明文字）
- 正向：`#2E8B57`；中性：`#9AA5B1`；负向：`#C0392B`
- 页面底色：`#F0F2F6`；卡片/图表面：`#FFFFFF`；侧栏：`#F5F7FA`；分隔线：`#E3E8EF`
- 正文：`#374151`；标题：`#1F3A5F`

字体：`"Microsoft YaHei", "SimHei", sans-serif`。标题 27px/700，区块标题 18px/600，KPI 标题 13px，KPI 数值 26px/700，正文 13px，注释 12px。圆角 4px，边框 1px；阴影只允许极轻的 `0 1px 2px rgba(31,58,95,.04)`，不使用发光。

图表统一：透明画布、白色面板、横向网格线 `rgba(0,0,0,.06)`、无纵向网格、图例在图表上方；颜色顺序为红、深蓝、金、绿、紫、青。

### 3.2 壳布局

- 左侧栏 232px：顶部品牌区，随后是“实时监测”“历史分析”两个分组，导航项与现有页面同名同序；底部系统名与数据说明。
- 主区：页面标题 + 副标题 + 2px 红色底线；右侧放页面级控件（例如刷新、全屏）。
- 内容最大宽度 1560px；页面内边距 26px；区块之间 22px。
- 页面标题和副标题来自各页模块；标题下方不再放大卡片，保持原系统“标题 + 说明 + 图表”的轻量结构。
- 内容面板用白底、1px 线、4px 圆角；KPI 卡左侧 3px 红边，不使用整块彩色背景。
- 导航图标使用 16px 单色内联 SVG，不使用 emoji。

### 3.3 监测大屏的浅色形态

监测页不再有独立的品牌顶栏和固定 1920×1080 舞台，也不再通过 iframe 嵌套；它是 SPA 内与历史页同级的路由页面，共用同一个侧栏、页头与视觉令牌：

- 页头：标题“监测大屏”，右侧为阶段点/文本、日期、1×/2×/5×/10×、暂停、重置、全屏。
- 第一行：4 个 KPI（模拟时间、实时速率、累计事件、累计告警）。
- 第二行：60 秒逐秒发帖主图（柱 + 正面占比线）+ 情感 100% 堆叠面积。
- 第三行：热点话题 Top10 + 地域分布 Top10 + 逐秒数据表（16 行可见 + 1 行缓冲，共渲染 17 行）。
- 底部：实时告警横条。
- 不再设置固定 1920×1080 舞台或整体 scale；用 CSS Grid 随容器流式布局。1920×1080 下主图约 300px、底栏约 300px；1440×900 下主图约 260px、底栏约 240px，面板最小高度和表格行高用 `clamp()` 与容器高度计算，窗口尺寸变化时用 ResizeObserver 重算。
- 全屏时给 `#app` 增加 `.is-fullscreen`：隐藏侧栏与页头装饰，保留监测页标题、阶段、速度、暂停、重置、退出全屏；不复制 DOM、不嵌套 iframe。
- 若浅色在投屏上对比度不足，才给监测页加克制的深色变体；其他页保持浅色。判定标准：正文对比度不低于 4.5:1，图表主色在投影环境可区分。不预先做主题切换开关。

## 4. 页面与接口契约

所有历史接口返回 JSON；日期为 `YYYY-MM-DD` 字符串，比率为 0~1 的小数。KPI 统一为：

```json
{"label": "微博推文", "value": "4089.4 万", "hint": "2019-12-01 至 2020-04-30"}
```

页面初始接口把图表所需的聚合结果直接算好，浏览器不做大表聚合。初始接口负责给出默认选项并在响应里回显；前端不需要额外的 meta 请求。

错误响应统一为 `{"ok": false, "error": "具体原因"}`，HTTP 状态为 400/404/500；图索引预热返回 202 `{"ok": false, "status": "warming", "retry_after": 1}`。成功响应直接返回页面对象，不额外包一层 data。

### 4.1 数据概览

路由 `/overview`，接口 `GET /api/overview`。

- KPI：微博推文、用户画像、带坐标推文、用户级转发边。
- 图：2020-01-20 起每日推文量（柱）+ 正面占比（右轴线，范围 60~92）。
- 表：8 个数据集的记录数、体积。
- 卡片：数据接入、计算、存储、应用四层。
- 返回：`kpis`、`daily[{day,posts,positive_share}]`、`inventory[{name,rows,size_mb}]`、`layers[{name,description}]`、`span`。
- 口径：`daily` 只返回 2020-01-20（全量采集起点）起的 102 天；`span` 是全量 2019-12-01 至 2020-04-30 的 152 天，两者不要混用。

数据来源：`output/sentiment_daily_parquet`、各数据集 Parquet 元数据；不扫描 4089 万行正文。

### 4.2 空间热点

路由 `/geo`，接口 `GET /api/geo`。

- KPI：覆盖网格、最热网格发帖量、用户省份取值、境内推文占比。
- 图 1：0.25° 网格散点地图，仅 `posts >= 500`；点大小/颜色按 log10 发帖量；范围经度 74~135、纬度 16~54。
- 图 2：省份推文量 Top15 横向柱，柱末标注平均转发。
- 图 3：省份发言占比折线，多选，默认湖北、广东、北京、上海、浙江、海外；叠加 2020-01-23 至 2020-04-08 封城区间。
- 返回：`kpis`、`grid[{glon,glat,posts,users,reposts,v}]`、`province[{province,posts,users,avg_reposts}]`、`share{provinces,rows[{day,province,share}]}`、`lockdown{start,end}`。
- 口径：地图只画 `posts >= 500` 的网格；`grid` 返回全量供 KPI 使用。境内推文占比固定为经度 73~136、纬度 3~54 的 `posts` 之和除以全部 `grid.posts`；地图视野另设为 74~135 / 16~54，两者不可混用。

数据来源：`geo_grid_parquet`（26,851 行）、`geo_province_parquet`（298 行）、`geo_share_daily.csv`（912 行）。

### 4.3 热点话题

路由 `/topics`，接口 `GET /api/topics` 与 `GET /api/topics/daily?topic=`。

- KPI：话题标签数、话题提及数、最热话题、登上热搜的话题数。
- 图 1：话题规模 Top20 横向柱（按提及次数）。
- 图 2：单话题逐日提及柱 + 参与用户线；下拉选项为 Top60，默认第 2 个。
- 图 3：热搜峰值热度 vs 推文提及，双对数散点（19,064 个点，使用 WebGL scattergl）；显示三个相关系数。
- 表：发帖量最高 8 个、热搜热度最高 8 个。
- 返回：`kpis`、`top20[{topic,occurrences,posts,users}]`、`options[60]`、`default_topic`、`scatter[{topic,occurrences,peak_heat,appearances,best_rank}]`、`correlations{peak_heat,appearances,best_rank}`、`tables{top_posts[8],top_heat[8]}`、`notes`。
- 单话题返回：`topic`、`rows[{day,occurrences,users}]`、`caption`。

数据来源：`topic_stats_parquet`（564,870 行）、`topic_daily_parquet`（2,157,912 行，按 topic 过滤）、`hotsearch_vs_topic.csv`（19,064 行）。

### 4.4 传播分析

路由 `/cascade`，接口 `GET /api/cascade` 与 `GET /api/cascade/growth?orig_id=`。

- KPI：转发级联、最大级联、转发破千的微博、平均规模。
- 图 1：级联规模分布，固定 12 个边界 `[1,2,3,6,11,21,51,101,501,1001,5001,60000]`，产生 11 个区间：1~1、2~2、3~5、6~10、11~20、21~50、51~100、101~500、501~1000、1001~5000、5001~59999；纵轴对数。
- 图 2：单条微博逐小时新增转发柱 + 累计线；下拉候选为有逐小时数据的 Top20。
- 表：转发量 Top20 与原作者粉丝数、粉丝排名、省份。
- 图 3：各极性推文平均转发量柱。
- 图 4：各极性推文在转发区间上的占比（对数纵轴）。
- 表：情感极性汇总。
- 返回：`kpis`、`bins[{label,count}]`、`candidates`、`top[{orig_id,reposters,target_user,fans_num,fans_rank,province}]`、`sentiment{polarity,buckets}`、`notes`、`caption`。
- 单条返回：`orig_id`、`rows[{hour,new_reposters}]`、`caption`。

数据来源：`cascade_stats.parquet`（293,631 行）、`cascade_growth_parquet`（6,747 行）、`ui_graph_users_parquet`、两个情感 CSV。直方图在服务端聚合，不把 29 万行原始级联发给浏览器。

### 4.5 影响力与社区

路由 `/influence`，接口 `GET /api/influence` 与 `GET /api/influence/community?id=`。

- KPI：转发图节点、社区数量、最大入度、零入度用户。
- 表：PageRank Top20。
- 图 1：粉丝数（对数）vs PageRank（对数）散点；全部用户抽样 3 万（固定随机种子 7）+ 影响力前 100 红色高亮；1 万粉丝竖线。
- 图 2：社区规模 Top20 横向柱。
- 社区画像：下拉选择社区；规模、平均粉丝数；性别 Top5、省份 Top5 横向柱。
- 返回：`kpis`、`top20`、`scatter{sample,top100}`、`communities`、`default_community`、`community`。
- 社区返回：`id`、`size`、`avg_fans`、`gender`、`province`。

数据来源：`ui_graph_users_parquet`（2,336,558 行）。

### 4.6 用户画像查询

路由 `/profile`，接口 `GET /api/profile?user_id=`。

- 默认 id：`a7cc49c3878a4842`。
- 输入：16 位十六进制用户 id。
- 画像 KPI：粉丝数、性别、所在地、会员等级（画像存在时）。
- 图指标 KPI：被转发次数、转发次数、PageRank、所属社区（图节点存在时）。
- 两张表：他转发过谁（Top10，按次数、首次时间）、谁转发过他（Top10）。
- 空态：画像不存在但图节点存在时，仍展示图指标；两者都不存在时提示 id 无效。
- 返回：`status`（`ok` / `invalid`）、`profile{user_id,fans_num,gender,province,city,vip_level}|null`、`graph{in_degree,out_degree,pagerank,leiden}|null`、`out{count,rows[{user_id,count,first_time}]}`、`in{count,rows[{user_id,count,first_time}]}`、`message`。两边都查不到时 `status=invalid`，`message` 原文为“用户画像与转发图中都没有这个 id。注意 id 是 16 位十六进制字符串。”；只有画像或只有图节点时仍返回 200，用 `null` 表示缺失部分。

数据来源：`ui_user_index_parquet`（20,000,000 行，Arrow 过滤）、`ui_graph_users_parquet`、`repost_user_edges_parquet`（3,260,465 行，缓存后过滤）。

### 4.7 关系发现

路由 `/relations`，接口 `GET /api/relations?a=&b=`。

- 默认：PageRank Top6 中的第 1 和第 4 个用户。
- 输入两个用户 id，计算无向最短转发链路。
- 输出：链路长度、中间人数、网络节点数 KPI；链路详情表（序号、用户、粉丝数、被转发、PageRank、省份、社区）；逐跳方向说明；双方一跳邻居数。
- 空/错误态：id 不在图中、两点不连通、两点相同，分别给出原系统对应文案。
- 返回：`status`（`ok` / `invalid` / `disconnected` / `same` / `graph_not_ready`）、`defaults`、`a`、`b`、`path`（用户 id 数组）、`rows[{seq,user_id,fans_num,in_degree,pagerank,province,community}]`、`directions[{hop,text}]`、`one_hop{a{reposters,follows},b{reposters,follows}}`、`message`。
- 状态文案由后端原样返回，前端不硬编码：`invalid` 为“至少有一个 id 不在转发关系图中。注意 id 是 16 位十六进制字符串。”；`disconnected` 为“这两个用户在转发网络中不连通——他们分属不同的弱连通分量……”；`same` 为“两个 id 相同，链路长度为 0。”；`graph_not_ready` 只在 202 预热响应中出现。

数据来源：`repost_user_edges_parquet` 构建的无向图；不预先计算所有点对。

### 4.8 传播模拟

路由 `/simulate`，接口 `GET /api/simulate?seed=&prob=&rounds=`，以及二级接口 `GET /api/simulate/sensitivity`、`GET /api/simulate/probe`。

- 起始用户：PageRank Top30 下拉。
- 概率 0.01~0.30，步长 0.01，默认 0.05；轮数 1~15，默认 8。
- KPI：最终感染人数、峰值轮次、实测被转发、传播概率。
- 图 1：逐轮新增柱 + 累计感染线。
- 图 2：概率敏感性折线，固定 8 个概率点。
- 表：不同起点（入度第 1、1001、50001 名）的最终感染对比。
- `GET /api/simulate` 只跑当前设置的一次独立级联，返回 `seeds[{user_id,label}]`、`seed`、`prob`、`rounds`、`kpis`、`growth[{round,new, cumulative}]`、`notes`、`caption`；首包不包含敏感性和起点对比，避免一次请求跑 12 次级联。
- `GET /api/simulate/sensitivity?seed=&prob=&rounds=` 返回 `probs[8]`、`finals[8]`、`current`；固定概率点 `[0.01,0.02,0.03,0.05,0.08,0.12,0.18,0.25]`，8 次模拟。
- `GET /api/simulate/probe?seed=&prob=&rounds=` 返回 `rows[{user_id,reposters,fans_num,infected}]`；固定入度第 1、1001、50001 名三个起点，3 次模拟。
- 前端先画首包，再并行请求 sensitivity/probe 的子图；两段都有 Skeleton，不阻塞首屏。结果按 `(seed,prob,rounds)` 缓存，随机种子固定 42，保证重复请求一致。

### 4.9 监测大屏

路由 `/live`，沿用现有接口：

- `GET /api/snapshot`：60 秒稠密秒序列、话题/地域 Top10、告警、KPI、status。
- `POST /api/control`：速度 1/2/5/10、暂停。
- `POST /api/reset`：run_id+1、起点 2020-01-22 00:00、保留速度、删除 `hot/alert_acks.json`，返回 `{ok, run_id, start_ts}`。
- `POST /api/ack`：告警“新/已确认/已忽略”，写 `hot/alert_acks.json`。
- 重置状态机：`idle → resetting → waiting → running`。前端确认后立即 `clearAll()`，把 `startTs` 设为 reset 响应里的 `start_ts`（不写死 `DEFAULT_START_TS`），丢弃所有旧 `run_id` 快照；新快照 `run_id` 一致且有秒数据后进入 running。

前端沿用当前已调通的 displayTime 推进、60 秒生长期/滑动窗口、16 行可见 + 1 行缓冲的表格传送带、Ranker 弹簧/碰撞/挤压动画、重置清空逻辑；只替换视觉令牌和布局容器，不重写数据逻辑。

### 4.10 子接口示例

`GET /api/profile?user_id=a7cc49c3878a4842`：

```json
{"status":"ok","profile":{"user_id":"a7cc49c3878a4842","fans_num":123456,"gender":"女","province":"湖北","city":"武汉","vip_level":"0"},"graph":{"in_degree":321,"out_degree":45,"pagerank":0.000123,"leiden":12},"out":{"count":45,"rows":[{"user_id":"...","count":3,"first_time":"2020-01-22 00:00:00"}]},"in":{"count":321,"rows":[{"user_id":"...","count":2,"first_time":"2020-01-22 00:00:00"}]},"message":""}
```

`GET /api/relations?a=...&b=...`：

```json
{"status":"ok","defaults":["...","..."],"a":"...","b":"...","path":["...","..."],"rows":[{"seq":0,"user_id":"...","fans_num":123,"in_degree":4,"pagerank":0.0001,"province":"湖北","community":12}],"directions":[{"hop":1,"text":"... 转发了 ... 的微博"}],"one_hop":{"a":{"reposters":3,"follows":5},"b":{"reposters":2,"follows":7}},"message":""}
```

`GET /api/simulate?seed=...&prob=0.05&rounds=8`：

```json
{"seeds":[{"user_id":"...","label":"... · 粉丝 1,234 · 被转发 56 人"}],"seed":"...","prob":0.05,"rounds":8,"kpis":[{"label":"最终感染人数","value":"1,234","hint":"占全网 0.052%"}],"growth":[{"round":0,"new":1,"cumulative":1}],"notes":[],"caption":""}
```

`GET /api/simulate/sensitivity?...` 返回 `{"probs":[...],"finals":[...],"current":0.05}`；`GET /api/simulate/probe?...` 返回 `{"rows":[{"user_id":"...","reposters":123,"fans_num":456,"infected":789}]}`。

## 5. 前端实现

### 5.1 文件结构

```
dashboard/web/
  index.html              壳、侧栏、页面容器
  style.css               设计令牌、壳、页面、监测大屏样式
  js/app.js               路由、导航、页面加载、全局错误提示
  js/api.js               fetch 封装、查询参数、超时
  js/format.js            数字/比率/日期/空值格式化
  js/charts.js            Plotly 主题、通用布局、scattergl 配置
  js/pages/overview.js
  js/pages/geo.js
  js/pages/topics.js
  js/pages/cascade.js
  js/pages/influence.js
  js/pages/profile.js
  js/pages/relations.js
  js/pages/simulate.js
  js/pages/live.js
  vendor/plotly.min.js     从 .venv 的 plotly 包复制的本地文件
```

每个页面模块导出 `mount(root, ctx)`，返回 `destroy()`。`ctx` 提供 `api`、`charts`、`format`、`navigate`。页面模块只操作 root 内的 DOM，不查询 `document.getElementById` 的全局 id。

**监测页迁移契约**：现有 `dashboard/web/index.html`、`style.css`、`app.js` 是固定 1920×1080 的独立页，不作为 SPA 的第二入口保留。改造时用新的 `index.html` 替换它，旧 `style.css` 整体重写，旧 `app.js` 移植为 `js/pages/live.js` 并模块化；旧文件如需留档，移动到 `dashboard/web/_legacy/`，最终运行目录中不能同时存在两套入口或 iframe。`live.js` 的 `destroy()` 必须取消 RAF、`setInterval` 轮询、`ResizeObserver`、Canvas 事件与未完成请求，清空 Ranker/表格状态；否则切页后动画会在后台继续跑。

### 5.2 路由与加载

- 路由表：`/overview`、`/geo`、`/topics`、`/cascade`、`/influence`、`/profile`、`/relations`、`/simulate`、`/live`；`/` 重定向到 `/overview`。
- 点击导航：`history.pushState`；`popstate` 重新渲染对应页；不整页刷新。
- 每次切换先显示该页骨架（标题 + 3~4 个 Skeleton 块），再 `await import()` 并取数；旧请求用 AbortController 取消，避免快速切换时旧页面覆盖新页面。
- 图相关请求在索引未就绪时收到 202；`api.js` 识别 `status=warming`，按 `retry_after` 轮询并继续显示 Skeleton，最多 30 秒；普通历史接口超时 8 秒，图接口 30 秒。
- 页面首次访问才加载模块；Plotly 在第一个历史页需要图表时才加载，之后复用。
- 页面的 GET 初始数据在内存中缓存；回到同一页时先渲染缓存，再后台刷新。历史数据刷新不频繁，缓存减少切页等待。
- 监测页独立轮询，不复用历史缓存。

### 5.3 图表适配

- `charts.js` 统一 `layout(height, opts)`：字体、透明背景、边距、网格、图例、hover 字体。
- 散点超过 5,000 点时优先 `scattergl`；地图、横向柱、折线保持 SVG。
- Plotly 配置：`displayModeBar: false`、`responsive: true`；需要缩放的图保留滚轮缩放，不显示工具栏。
- 窗口 resize 用 ResizeObserver 调 `Plotly.Plots.resize`；页面销毁时 `Plotly.purge`。
- 表格用原生 table，数字右对齐，表头浅灰底；不使用 DataGrid 依赖。

### 5.4 交互与空态

- 载入中：Skeleton，不显示“0”误导。
- 接口失败：页面内错误条 + “重试”按钮；侧栏和导航仍可用。
- 无数据：图表区域显示“暂无数据”，表格显示“无记录”，KPI 显示 N/A 或 0 按语义选择。
- 所有分析注释随页面显示，保留原报告口径；不把结论硬编码成与数据无关的断言。
- 输入校验在前端做即时提示，后端仍做最终校验。

## 6. 后端实现

### 6.1 模块

- `dashboard/server.py`：HTTP 路由、静态文件、现有实时接口；新增历史接口分发。
- `dashboard/history.py`：路径常量、Parquet/CSV 读取、DataFrame 缓存、页面聚合函数；不 import Streamlit。
- `dashboard/graph.py`：纯 NumPy/SciPy 图算法（读边、建索引、最短路径、一跳邻居、独立级联）；不 import Streamlit。
- 现有 `stream/` 实时链路不修改；`stream/start_all.ps1` 改为不再启动 Streamlit。

### 6.2 缓存与预热

- 静态表（概览、空间、话题统计、级联统计、影响力、图用户）首次读取后常驻；图用户只保留 `user_id,in_degree,out_degree,pagerank,leiden,gender,province,city,fans_num,vip_level` 十列，不加载 `birthday,wcc_id,louvain`。
- 边表只保留 `source_user,target_user,weight,first_time`；页面级结果只缓存 JSON（`lru_cache(maxsize=16)` 级别），不缓存每次请求生成的大 DataFrame。
- 单话题、单级联、单社区、单用户、关系查询用带上限的缓存；关系/模拟结果按参数缓存。
- 服务启动后启动 daemon 线程预热：`ui_graph_users_parquet`、`repost_user_edges_parquet`、图索引。图索引用单飞锁 + `Event` 只构建一次，失败时记录状态并允许下一次请求重试；`/api/health` 暴露 `graph_ready` 与 `graph_building`。
- 内存目标：dashboard 进程常驻 RSS 控制在 900MB 以内；当前子集实测图用户 222.6MB、边表 199.0MB、两个 CSR 约 60~80MB，页面 JSON 缓存另计。超过预算时优先把边表 `first_time` 按需加载。
- `history.py` / `graph.py` 不 import `app/common.py`（该模块会 import Streamlit），路径常量在 `dashboard/paths.py` 或模块内独立定义。
- 不在请求中读取 4089 万行正文；概览的数据集规模只读 Parquet 元数据。
- 读取 CSV 时显式指定 `encoding="utf-8"`；输出 `ensure_ascii=False`。

### 6.3 路由与校验

- `GET /` 和已知 SPA 路径返回 `index.html`；静态文件仍从 WEB_DIR 读取并做路径穿越校验。
- `GET /api/health` 除 `ok/time/phase` 外增加 `graph_ready`、`graph_building`；图索引未就绪时，`/api/relations`、`/api/simulate` 及其二级接口返回 202 `{ok:false,status:"warming",retry_after:1}`，不阻塞 handler；`/api/profile`、`/api/influence` 只依赖画像表，不等图索引。
- `GET /api/...` 未知接口返回 404 JSON；参数缺失或非法返回 400 JSON。
- `topic` 必须在前 60 个话题内；`orig_id` 必须在级联候选中；`user_id` 非空且长度合理；`seed` 必须在 Top30 内；`prob` 限制在 0.01~0.30；`rounds` 限制在 1~15。
- 所有响应带 `Content-Length`；静态文件 `no-store`；Plotly 资源允许浏览器缓存一天，文件名带版本查询参数。
- 保持现有 POST 请求体消费逻辑，避免 keep-alive 下出现 `{}GET` 导致 501 的问题。

### 6.4 数据正确性

- 页面 KPI 和表格必须与旧 Streamlit 页的统计口径一致；现有数字作为回归基准：推文 40,893,832、用户 20,000,000、转发边 3,260,465、话题 564,870、级联 293,631、画像表图节点 2,336,558。
- 关系/模拟的图索引以边表去重后的节点为准（实测 2,359,438；比画像表多出的是不在画像样本中的节点），不要把两个数字混为同一个 KPI。
- 时间字段统一为日期字符串；不把 UTC/北京时间的时区逻辑混入历史页。
- 浮点数在 JSON 中保留合理精度（比率 4 位、PageRank 6 位），避免 NaN/Infinity；空值用 `null`，前端显示 N/A。

## 7. 性能设计

### 7.1 预算

- 首屏壳（HTML+CSS+app.js，未含 Plotly）本地加载 < 300ms；首屏内容在数据接口返回后 1 帧内绘制。
- 概览/空间/话题/传播初始接口热缓存 < 300ms；影响力首次 < 1.5s；画像查询 < 500ms；关系路径热缓存后 p95 < 2.5s；模拟首包 < 800ms；敏感性 8 次模拟 < 4s；起点对比 3 次模拟 < 2s。
- 图索引首次构建允许 5~15s，但只发生在后台预热或首次图页面，页面显示 Skeleton 或 202 轮询，不把请求卡死在 8 秒。
- 页面切换不重新请求 HTML/CSS/JS；只取当前页 JSON。
- 监测快照接口保持 < 150ms；轮询 550ms；前端 60fps 动画。
- 单个历史 JSON 尽量 < 2MB；热搜散点 19k 点、影响力 30k 点用 WebGL。

### 7.2 为什么能比 Streamlit 快

- Streamlit 每次交互都重跑脚本；SPA 的导航和控件只更新局部 DOM。
- Streamlit 首次加载会加载其前端运行时并建立 WebSocket；SPA 只有静态壳与当前页数据。
- 历史页数据只读预计算 Parquet/CSV，不触碰 4089 万行原始正文。
- 图索引与静态表常驻内存，避免每次切页重建。

### 7.3 降级

- Plotly 加载失败：显示“图表资源加载失败，请刷新”，表格/KPI 仍可用。
- 图索引构建失败：关系/模拟页显示错误和重试；其他页不受影响。
- 实时流未启动：监测页显示“等待数据/回放器未运行”，保留空坐标轴，不显示旧数据。
- 接口超时：普通历史接口 8 秒；关系/模拟接口 30 秒并支持 202 轮询；超时显示重试，不把服务端仍在预热误报成数据错误。

## 8. 验收与测试

### 8.1 接口

- 新增 `scripts/check_api.py`：对 9 个初始接口和 6 个子接口逐一请求，断言 HTTP 200/202、字段完整、无 NaN/Infinity；用已知基准数字核对 KPI；用默认用户核对画像/关系/模拟。
- 参数越界、未知 id、未知路由断言 400/404，不抛 500；预热状态允许 202 且带 `retry_after`。
- 脚本可在 dashboard 运行后重复执行；浏览器截图仍保留手工检查。

### 8.2 浏览器

- 1920×1080、1440×900 两个视口逐页截图；检查无横向滚动、无遮挡、图表自适应。
- 控制台无 error；静态资源全部 200；Plotly 只在首次图表页加载一次。
- 页面切换不整页刷新；浏览器前进/后退可用；直接打开 /geo、/live 等深链可用。
- 监测页：1x 逐秒、10x 加速、暂停/继续、重置归零、空坐标轴、从起点重新生长、表格连续滑动、排行榜升降动画、告警确认。
- 视觉检查：浅色、无发光/霓虹/玻璃效果；与旧 Streamlit 概览截图并排比较，色板和字号一致。

### 8.3 启动与退役

- `stream/start_all.ps1` 只启动 stream job、replay、dashboard server；等待 ack 与 health；输出 8601 地址。
- 不再启动 8501 Streamlit；如旧进程还在，启动脚本停止它。
- `app/` 下旧页面文件可以保留作为参考，但不再是入口；文档注明 Streamlit 已退役。
- 最终从 8601 打开 9 个页面完成一次端到端检查。

## 9. 风险与对策

| 风险 | 影响 | 对策 |
| --- | --- | --- |
| Plotly 4.8MB 首次加载 | 首个图表页稍慢 | 本地文件、懒加载、浏览器缓存；壳与数据先出现。 |
| 图索引构建慢/占内存 | 关系/模拟首次打开慢 | 启动后台预热；页面 Skeleton；索引只建一次。 |
| 浅色大屏对比度不足 | 投屏看不清 | 先按浅色实现并用实际投屏/截图检查；不达标才给监测页深色变体。 |
| 固定舞台改为流式布局后动画错位 | 表格/排行榜跳动 | 用容器尺寸计算行高，ResizeObserver 重算；保留现有弹簧参数并回归截图。 |
| 旧 live 页面残留第二实例 | 双轮询/双动画/内存泄漏 | 旧三文件替换或归档；`live.js` 提供 `destroy()`，切页必停 RAF/interval/observer/请求。 |
| 图索引预热与请求超时冲突 | 关系/模拟首开误报失败 | `/api/health` 暴露 `graph_ready`；图接口 202 + `retry_after`；前端轮询 30 秒。 |
| 常驻图数据内存过高 | dashboard 进程占用过大 | 只读 10 列画像 + 4 列边；RSS 目标 900MB；超限时按需加载 `first_time`。 |
| 旧分析文案/口径丢失 | 报告与页面对不上 | 文案随接口返回或原样迁移；KPI 用基准数字回归。 |
| JSON 过大 | 切页卡顿 | 服务端聚合；散点用 WebGL；只传图表所需字段。 |
| 旧 Streamlit 进程残留 | 用户仍打开慢页面 | start_all 停止旧进程；文档与入口统一到 8601。 |

## 10. 实施顺序

1. 后端历史数据层：`history.py`、`graph.py`、API 路由与缓存；用 curl/Python 做接口回归。
2. 前端壳：index、样式令牌、路由、概览页；验证首屏与切页。
3. 历史页逐个迁移：空间、话题、传播、影响力、画像、关系、模拟；每页完成接口 + 图表 + 空态 + 截图。
4. 监测页浅色整合：布局、Canvas 颜色、表格/排行榜、重置与全屏；1x/10x 回归。
5. 启动脚本退役 Streamlit；9 页端到端验收、性能记录、最终截图。

## 11. 待批准事项

请确认以下设计选择后再进入实现：

1. 8601 作为唯一入口，`/overview` 等路径由 SPA 路由接管，旧 8501 不再启动。
2. 历史页使用本地 Plotly.js，监测页保留 Canvas 动画；不引入前端框架或构建工具。
3. 监测大屏先做浅色并实际检查投屏对比度；只有不达标才退回克制的深色变体。
4. 保留全部分析口径、图表含义和交互选项；只重构展示层与数据接口，不改数据生产链路。
