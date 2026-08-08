# StockAI-Web 开发进度

## 项目信息
- **GitHub**：https://github.com/yueyoue/stockai-web
- **启动日期**：2026-08-08
- **部署方式**：Docker Compose + GitHub Actions 自动构建
- **镜像地址**：ghcr.io/yueyoue/stockai-web:latest

---

## 当前状态：🟢 五个核心模块全部完成

### 模块完成情况

| # | 模块 | 状态 | 完成日期 | 核心文件 |
|---|------|------|----------|----------|
| 1 | 数据采集 + K线可视化 | ✅ 完成 | 2026-08-08 | data_fetcher.py, stock_service.py |
| 2 | 基本面分析 | ✅ 完成 | 2026-08-08 | financial_service.py |
| 3 | 卖方研报聚合 | ✅ 完成 | 2026-08-08 | report_service.py |
| 4 | AI问股 | ✅ 完成 | 2026-08-08 | ai_service.py |
| 5 | 自选股 + 推送 | ✅ 完成 | 2026-08-08 | push_service.py, watchlist.py(路由) |

---

## 模块详情

### 模块1：数据采集 + K线可视化

| 功能 | 文件 | 说明 |
|------|------|------|
| 数据源适配器 | `services/data_fetcher.py` | AkShare(主) + Baostock(备)，自动降级 |
| 股票数据服务 | `services/stock_service.py` | K线读写、增量同步、技术指标计算 |
| K线图表 | `templates/stock.html` | ECharts 蜡烛图 + MA均线 |
| 技术指标 | stock_service.py | MA5/10/20/60、MACD、KDJ、RSI、BOLL |
| 定时任务 | `tasks/scheduler.py` | 每日18:00同步股票列表、16:30同步K线 |
| 数据模型 | `models/stock.py` | StockBasic, StockDailyKline 等6张表 |

### 模块2：基本面分析

| 功能 | 文件 | 说明 |
|------|------|------|
| 财务指标采集 | `services/financial_service.py` | PE/PB/ROE/毛利率/负债率/增速 |
| 估值评级 | financial_service.py | 综合评分0-100，5档评级 |
| 前端面板 | `templates/stock.html` | 核心指标卡片 + 盈利条 + 风险排雷 + 趋势图 |
| API路由 | `routers/financial.py` | /api/financial/{code}, /rating, /sync |

### 模块3：卖方研报聚合

| 功能 | 文件 | 说明 |
|------|------|------|
| 研报采集 | `services/report_service.py` | 全市场研报、自动分类(个股/行业/策略) |
| 去重机制 | report_service.py | MD5(title+org+date) 哈希去重 |
| 研报频道 | `templates/reports.html` | 全市场聚合、筛选、分页 |
| 统计图表 | reports.html | 评级分布饼图、每日趋势、机构排名 |
| 个股研报 | `templates/stock.html` | 个股页内嵌研报列表 |

### 模块4：AI问股

| 功能 | 文件 | 说明 |
|------|------|------|
| AI服务 | `services/ai_service.py` | LLM调用、意图识别、数据组装 |
| 对话页面 | `templates/chat.html` | 对话式交互、快捷问题、Markdown渲染 |
| 决策仪表盘 | ai_service.py | /api/chat/dashboard 生成综合报告 |
| API路由 | `routers/chat.py` | /api/chat/query, /dashboard, /history |

### 模块5：自选股 + 推送

| 功能 | 文件 | 说明 |
|------|------|------|
| 自选股管理 | `routers/watchlist.py` | 增删改查、搜索添加、实时价格 |
| 推送服务 | `services/push_service.py` | 钉钉/企微/Email 适配器 |
| 推送配置 | watchlist.py | Webhook保存、一键测试 |
| 前端页面 | `templates/watchlist.html` | 自选股表格 + 推送配置面板 |

---

## 页面清单

| 路径 | 页面 | 功能 |
|------|------|------|
| `/` | 首页 | 股票搜索、数据同步入口、热门股票 |
| `/stock/{code}` | 个股详情 | K线图、技术指标、基本面、研报 |
| `/reports` | 研报频道 | 全市场研报聚合、筛选、统计 |
| `/watchlist` | 自选股 | 自选股管理、推送配置 |
| `/chat` | AI问股 | 对话式智能问答 |
| `/health` | 健康检查 | 服务状态 |

---

## Git 提交记录

| 日期 | 提交 | 说明 |
|------|------|------|
| 2026-08-08 | `9bcb664` | 初始化项目：开发文档 + 进度文档 |
| 2026-08-08 | `55957c5` | README + .env.example |
| 2026-08-08 | `5a0464b` | GitHub Actions 自动构建 |
| 2026-08-08 | `be48a7c` | 一键安装脚本 |
| 2026-08-08 | `a0795d9` | 补充完整项目代码 |
| 2026-08-08 | `299e41f` | **模块1**：数据采集+K线可视化 |
| 2026-08-08 | `1cc3c17` | **模块2**：基本面分析 |
| 2026-08-08 | `c7b577d` | **模块3**：卖方研报聚合 |
| 2026-08-08 | `3767709` | 研报频道页面 |
| 2026-08-08 | `57c8a21` | **模块4+5**：AI问股 + 自选股推送 |

---

## 待开发功能

### 高优先级
- [ ] 用户注册/登录（bcrypt + Session Cookie）
- [ ] 大盘指数实时数据（上证/深证/创业板）
- [ ] AI分析结果缓存（24h，减少LLM调用）
- [ ] LLM成本控制（简单问题走规则引擎）

### 中优先级
- [ ] 新闻舆情采集 + 情感分析
- [ ] 每日复盘批量推送（定时任务遍历自选股）
- [ ] 价格预警推送（到达阈值自动通知）
- [ ] 分区表自动维护（每年添加新分区）

### 低优先级（二期）
- [ ] 策略条件选股引擎
- [ ] 历史回测框架
- [ ] 模拟交易系统
- [ ] APP / 小程序 API

---

## 技术决策记录

| 日期 | 决策 | 原因 |
|------|------|------|
| 2026-08-08 | Python 全栈 | 爬虫/量化/LLM 全是 Python 强项 |
| 2026-08-08 | K线表联合主键+按年分区 | 1300万行查询优化 |
| 2026-08-08 | Docker Compose + GitHub Actions | 一键部署，镜像拉取 |
| 2026-08-08 | AkShare+Baostock 适配器 | 多数据源自动降级 |
| 2026-08-08 | 研报 MD5 哈希去重 | 避免重复入库 |
| 2026-08-08 | OpenAI SDK 兼容 DeepSeek | 统一接口，切换模型零成本 |
| 2026-08-08 | 推送适配器模式 | 新增渠道不改核心代码 |
