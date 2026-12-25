const NOTES = {
  "/live": "逐秒监测大屏正在迁移到新的前端，数据链路保持不变。",
  "/geo": "空间热点页正在迁移：网格地图、省份排行与发言占比将复用现有聚合结果。",
  "/topics": "热点话题页正在迁移：Top20、单话题逐日曲线与热搜散点将复用现有聚合结果。",
  "/cascade": "传播分析页正在迁移：级联分布、逐小时增长与情感差异将复用现有聚合结果。",
  "/influence": "影响力与社区页正在迁移：PageRank 排行、粉丝散点与社区画像将复用现有聚合结果。",
  "/profile": "用户画像查询页正在迁移：画像表与转发图指标将复用现有索引。",
  "/relations": "关系发现页正在迁移：最短转发链路与逐跳方向将复用现有图索引。",
  "/simulate": "传播模拟页正在迁移：独立级联、敏感性曲线与起点对比将复用现有图索引。",
};

export async function mount(root, ctx) {
  const title = ctx.pageTitle;
  const note = NOTES[ctx.route] || "页面正在迁移。";
  root.innerHTML = '<div class="page"><div class="page-head"><h1>' + ctx.format.esc(title) +
    '</h1><p>轻量前端正在按页迁移，数据接口已经就绪。</p></div><div class="page-rule"></div>' +
    '<div class="panel"><div class="empty-note">' + ctx.format.esc(note) + '</div></div></div>';
  return null;
}
