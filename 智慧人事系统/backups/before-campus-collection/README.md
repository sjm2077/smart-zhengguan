# 院长随手看 · 学院人才与队伍

原生 HTML/CSS/JavaScript + ECharts + Node.js，运行不需要 Django 或 Python。

## 启动

```sh
npm install
npm start
```

访问 http://localhost:3000。已运行的旧服务需要重启；PORT 环境变量可指定其他端口。

## 当前数据

默认读取 `outputs/field-policy-20261120/山东大学政管学院字段统一数据.xlsx`。2026-11-20 官网公开快照共 122 人，原模拟工作簿保留。姓名、人员类别为全部真实字段，其余业务字段整列虚拟并统一以 X 开头。完整分类见 [字段真实性清单](docs/字段真实性清单.md)。旧公开快照保留供追溯，不参与当前统计。

界面保留深蓝白色风格，提供院情总览、结构统计、机构对照、资料可用性、个人画像及业务明细。虚拟绩效和规划测算均标注为演示，不代表实际业务。

## 验证

```sh
npm run check
npm test
```

## 主要文件

- `server.js`：Excel 聚合、API 与静态资源
- `js/data.js`：数据加载和空值标准化
- `js/executive.js`：领导视图、下钻、画像
- `js/official.js`：公开资料统计与来源口径
- `js/workspace.js`：组合查询、排序、分页
- `js/main.js`：导航、明细和导出
- `tools/`：离线资料采集与工作簿构建（不影响纯 Node 平台运行）

图表与字体图标沿用 CDN；图表组件加载失败时仍可展开统计表查看数据。
