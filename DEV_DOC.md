# StockAI-Web A股AI智能投研平台 开发文档

## 文档概述

### 项目定位
一套**多用户Web端A股智能投研辅助系统**，提供行情可视化、技术量化、基本面诊断、AI自然语言问股、卖方研报聚合、自选股定时复盘推送。

### 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 后端框架 | Python 3.11 + FastAPI | 异步高性能，自带 OpenAPI 文档 |
| 前端模板 | Jinja2 + TailwindCSS + ECharts | 服务端渲染，暗色主题 |
| 数据库 | MySQL 8.0 | InnoDB，K线表按年分区 |
| 缓存 | Redis 7 | 热点数据、会话缓存 |
| 反向代理 | Nginx Alpine | 静态资源 + 转发 |
| 数据采集 | AkShare + Baostock | 适配器模式，自动降级 |
| 技术指标 | 自研计算（pandas） | MA/MACD/KDJ/RSI/BOLL |
| 大模型 | OpenAI SDK（兼容 DeepSeek） | 适配器模式，可切换 |
| 定时任务 | APScheduler | 盘后数据同步 |
| 部署 | Docker Compose + GitHub Actions | 镜像拉取，无需本地构建 |

---

## 一、项目结构

```
stockai-web/
├── docker-compose.yml              # Docker 编排（4个服务）
├── Dockerfile                      # Python 后端镜像
├── requirements.txt                # Python 依赖
├── .env / .env.example             # 环境变量
├── run.py                          # 启动入口（uvicorn）
├── install.sh                      # 一键安装脚本
│
├── sql/
│   └── init.sql                    # 数据库建表（首次自动执行）
├── nginx/
│   └── nginx.conf                  # Nginx 反向代理
│
├── app/
│   ├── main.py                     # FastAPI 主应用 + 路由注册 + 生命周期
│   ├── config.py                   # Pydantic Settings 配置管理
│   ├── database.py                 # SQLAlchemy 引擎 + Session
│   │
│   ├── models/                     # 数据模型（ORM）
│   │   ├── stock.py                # StockBasic, StockDailyKline, StockFinancialIndicator,
│   │   │                           # StockAnalysisCache, ResearchReport, StockNews
│   │   └── user.py                 # User, UserWatchlist, UserNotifyConfig, UserChatHistory
│   │
│   ├── routers/                    # API 路由
│   │   ├── stock.py                # /api/stock/* 行情数据
│   │   ├── financial.py            # /api/financial/* 基本面
│   │   ├── report.py               # /api/report/* 研报
│   │   ├── chat.py                 # /api/chat/* AI问股
│   │   ├── watchlist.py            # /api/watchlist/* 自选股 + 推送配置
│   │   └── auth.py                 # /auth/* 认证（待完善）
│   │
│   ├── services/                   # 业务逻辑层
│   │   ├── data_fetcher.py         # 数据源适配器（AkShare + Baostock）
│   │   ├── stock_service.py        # 股票数据服务（K线读写 + 技术指标计算）
│   │   ├── financial_service.py    # 财务指标采集 + 估值评级
│   │   ├── report_service.py       # 研报采集 + 去重 + 筛选
│   │   ├── ai_service.py           # AI问股（LLM调用 + 数据组装 + 意图识别）
│   │   └── push_service.py         # 推送服务（钉钉/企微/Email 适配器）
│   │
│   ├── tasks/
│   │   └── scheduler.py            # APScheduler 定时任务
│   │
│   ├── templates/                  # Jinja2 前端页面
│   │   ├── base.html               # 布局（导航栏 + 暗色主题）
│   │   ├── index.html              # 首页（搜索 + 股票列表同步）
│   │   ├── stock.html              # 个股详情（K线 + 基本面 + 研报 + 技术指标）
│   │   ├── reports.html            # 研报频道（全市场聚合 + 筛选）
│   │   ├── watchlist.html          # 自选股（管理 + 推送配置）
│   │   └── chat.html               # AI问股（对话式交互）
│   │
│   └── static/                     # 静态资源
│
├── DEV_DOC.md                      # 本文档
└── PROGRESS.md                     # 开发进度
```

---

## 二、数据库设计

### 2.1 用户私有数据

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| `users` | 用户表 | user_id, username, password_hash, user_level |
| `user_watchlist` | 自选股 | user_id, stock_code, remark, sort |
| `user_notify_config` | 推送配置 | user_id, channel(dingtalk/wecom/email), webhook, alert_rules |
| `user_chat_history` | 对话历史 | user_id, stock_code, question, answer |

### 2.2 全局市场数据

| 表名 | 说明 | 特殊设计 |
|------|------|----------|
| `stock_basic` | 股票基础信息 | stock_code 主键 |
| `stock_daily_kline` | 日线K线 | **联合主键**(stock_code, trade_date) + **按年分区** |
| `stock_financial_indicator` | 财务指标 | stock_code + report_date 唯一 |
| `stock_analysis_cache` | AI分析缓存 | stock_code + cache_date 唯一 |
| `research_reports` | 卖方研报 | **title_hash 去重**（MD5） |
| `stock_news` | 新闻舆情 | 按 news_time 分区 |

### 2.3 K线表分区方案

```sql
PARTITION BY RANGE (YEAR(`trade_date`)) (
  PARTITION p2020 VALUES LESS THAN (2021),
  ...
  PARTITION p2026 VALUES LESS THAN (2027),
  PARTITION pmax  VALUES LESS THAN MAXVALUE
);
```

每年1月需添加新年份分区，脚本见 `app/tasks/partition_maintenance.py`（待实现）。

---

## 三、API 接口文档

### 3.1 行情 `/api/stock`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/stock/search?q=关键字` | 搜索股票（代码/名称） |
| GET | `/api/stock/list` | 全部股票列表 |
| POST | `/api/stock/sync` | 同步股票列表（首次使用） |
| GET | `/api/stock/{code}` | 个股最新价格 |
| GET | `/api/stock/{code}/kline?days=120` | K线数据 |
| POST | `/api/stock/{code}/sync?days=365` | 同步K线数据 |
| GET | `/api/stock/{code}/indicators` | 技术指标（MA/MACD/KDJ/RSI/BOLL） |

### 3.2 基本面 `/api/financial`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/financial/{code}` | 财务指标摘要 |
| GET | `/api/financial/{code}/rating` | 估值评级（评分+详情） |
| POST | `/api/financial/{code}/sync` | 同步财务数据 |

### 3.3 研报 `/api/report`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/report/list` | 研报列表（支持 stock_code/org_name/rating/report_type/keyword/days/page 筛选） |
| POST | `/api/report/sync?report_type=all` | 同步研报（all/stock/industry/strategy/market） |
| GET | `/api/report/org-stats` | 机构统计 |
| GET | `/api/report/rating-stats` | 评级分布 |
| GET | `/api/report/daily-stats?days=30` | 每日研报数量 |
| GET | `/api/report/orgs` | 机构列表 |

### 3.4 AI问股 `/api/chat`

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat/query` | 问股（body: {question, user_id}） |
| GET | `/api/chat/dashboard?stock_code=` | AI决策仪表盘 |
| GET | `/api/chat/history?user_id=` | 对话历史 |

### 3.5 自选股 `/api/watchlist`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/watchlist/?user_id=1` | 自选股列表（含最新价） |
| POST | `/api/watchlist/add` | 添加自选（body: {stock_code}） |
| DELETE | `/api/watchlist/remove?stock_code=` | 移除自选 |
| GET | `/api/watchlist/notify` | 推送配置列表 |
| POST | `/api/watchlist/notify` | 保存推送配置 |
| DELETE | `/api/watchlist/notify?channel=` | 删除推送配置 |
| POST | `/api/watchlist/notify/test?channel=` | 测试推送 |

### 3.6 页面路由

| 路径 | 页面 |
|------|------|
| `/` | 首页（搜索 + 股票同步） |
| `/stock/{code}` | 个股详情（K线 + 基本面 + 研报 + 指标） |
| `/reports` | 研报频道（全市场聚合） |
| `/watchlist` | 自选股管理 + 推送配置 |
| `/chat` | AI问股对话 |
| `/health` | 健康检查 |

---

## 四、核心模块说明

### 4.1 数据采集（data_fetcher.py）

**适配器模式**：`DataProvider` 基类 → `AkShareProvider`（主）+ `BaostockProvider`（备）

```python
class DataProvider(ABC):
    def get_stock_list() -> pd.DataFrame
    def get_daily_kline(stock_code, start_date, end_date) -> pd.DataFrame
    def get_financial_indicator(stock_code) -> pd.DataFrame
```

`DataFetcher` 管理器自动降级：主源失败 → 切备用源。

### 4.2 技术指标（stock_service.py）

全部自研计算，不依赖 TA-Lib：

| 指标 | 方法 | 输出 |
|------|------|------|
| MA | `calc_ma()` | MA5/MA10/MA20/MA60 |
| MACD | `calc_macd()` | DIF/DEA/柱状图 |
| KDJ | `calc_kdj()` | K/D/J |
| RSI | `calc_rsi()` | RSI6/RSI12/RSI24 |
| BOLL | `calc_boll()` | 上轨/中轨/下轨 |

### 4.3 基本面分析（financial_service.py）

- 从 AkShare 获取 PE/PB/ROE/毛利率/负债率等
- 估值评级系统：根据 PE/PB/ROE/负债率/毛利率 综合评分（0-100）
- 评级等级：excellent(≥80) / good(≥60) / neutral(≥40) / warning(≥20) / poor(<20)

### 4.4 研报聚合（report_service.py）

- 支持个股研报、全市场研报、行业研报、策略研报
- 自动分类：根据标题关键词识别类型
- 去重：`title_hash = MD5(title + org_name + publish_date)`
- 筛选：类型/评级/机构/时间/关键词 组合

### 4.5 AI问股（ai_service.py）

**流程**：
1. 提取股票代码（正则）/ 股票名称（数据库模糊匹配）
2. 组装上下文：行情 + 财务 + 研报 → 注入 Prompt
3. 调用 LLM（OpenAI SDK 兼容 DeepSeek）
4. 保存对话历史

**成本控制**：
- 简单问题不调 LLM（待实现）
- 结果缓存 24h（待实现）
- Token 上限 2000

### 4.6 推送服务（push_service.py）

**适配器模式**：

| 渠道 | 类 | 协议 |
|------|-----|------|
| 钉钉 | `DingTalkProvider` | Webhook POST |
| 企微 | `WeComProvider` | Webhook POST |
| Email | `EmailProvider` | SMTP SSL |

---

## 五、部署说明

### 5.1 Docker Compose 服务

| 容器 | 镜像 | 端口 | 说明 |
|------|------|------|------|
| stockai-backend | ghcr.io/yueyoue/stockai-web:latest | 8000 | FastAPI + 定时任务 |
| stockai-mysql | mysql:8.0 | 3307 | 数据库 |
| stockai-redis | redis:7-alpine | 6379 | 缓存 |
| stockai-nginx | nginx:alpine | 9000 | 反向代理 |

### 5.2 环境变量

```bash
# 数据库
MYSQL_ROOT_PASSWORD=***  DB_PASSWORD=***

# Redis
REDIS_HOST=redis  REDIS_PORT=6379

# 安全
SECRET_KEY=***

# LLM
LLM_PROVIDER=deepseek
LLM_API_KEY=***
LLM_MODEL=deepseek-chat
LLM_BASE_URL=https://api.deepseek.com
```

### 5.3 一键部署

```bash
git clone https://github.com/yueyoue/stockai-web.git && cd stockai-web
cp .env.example .env && nano .env
docker compose up -d
```

### 5.4 更新

```bash
git pull && docker compose pull && docker compose up -d
```

### 5.5 GitHub Actions 自动构建

推送到 `main` 分支自动触发构建，镜像推到 `ghcr.io/yueyoue/stockai-web:latest`。

---

## 六、待开发功能

### 高优先级
- [ ] 用户注册/登录（bcrypt + Session）
- [ ] 大盘指数实时数据
- [ ] AI分析结果缓存（24h）
- [ ] LLM 调用成本控制（简单问题走规则引擎）

### 中优先级
- [ ] 新闻舆情采集 + 情感分析
- [ ] 每日复盘批量推送（APScheduler）
- [ ] 价格预警推送
- [ ] 分区表自动维护脚本

### 低优先级（二期）
- [ ] 策略条件选股引擎
- [ ] 历史回测框架
- [ ] 模拟交易系统
- [ ] APP / 小程序 API

---

## 七、开发注意事项

1. **数据源稳定性**：AkShare 接口可能改版，所有采集代码必须 try-catch + 多源降级
2. **LLM 幻觉**：AI 回答必须标注"仅供参考"，Prompt 中强制要求
3. **研报版权**：不存储 PDF 原文，仅保存外链
4. **爬虫频率**：控制请求间隔，防止 IP 封禁
5. **数据库连接**：使用连接池（pool_size=10），避免连接泄漏
6. **前端 ECharts**：超过 500 数据点时使用 dataZoom 懒加载
7. **分区表**：每年 1 月需添加新年份分区
