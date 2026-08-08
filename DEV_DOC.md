# StockAI-Web A股AI智能投研平台 开发文档

## 文档概述

### 项目定位
一套**多用户Web端A股智能投研辅助系统**，对标开源项目 `daily_stock_analysis` 核心能力，补齐市面开源项目稀缺的**卖方研报聚合**功能；同时复刻芝士财富免费版基本面展示能力。

面向个人投研、复盘、盯盘需求，提供行情可视化、技术量化、基本面诊断、AI自然语言问股、自动研报解读、舆情分析、自选股定时复盘消息推送。

架构分层解耦，预留充足接口，后期可扩展策略选股、回测引擎、模拟交易、实盘对接模块。

### 核心功能清单（一期目标）
1. 多用户账户体系，独立自选股、独立推送规则、独立预警配置
2. 底层多源数据底座（行情、财报、公告、舆情、卖方研报）
3. 技术面量化分析引擎、K线可视化、指标信号识别
4. 基本面分析模块（估值、ROE、盈利、财务排雷，对标芝士财富免费功能）
5. AI智能投研模块
   - 自然语言对话问股
   - AI自动生成个股决策仪表盘
   - 消息舆情情感解读
   - 卖方研报AI摘要提取
6. 自选股定时复盘、异动信号自动多渠道推送
7. Web可视化前端工作台（Python FastAPI + Jinja2 模板）
8. 卖方券商研报聚合（差异化核心功能）

### 适用运行环境
- **开发/测试**：2核4G VPS 或飞牛NAS Docker
- **生产推荐**：4核8G内存
- **部署方式**：Docker Compose 一键部署

---

## 一、整体技术架构设计

### 1.1 技术栈（Python 全栈方案）

> ✅ 采用 Python 全栈方案，Docker Compose 一键部署，降低运维复杂度

```
【前端展示层】FastAPI + Jinja2 模板 + ECharts + TailwindCSS
        ↓
【业务计算层】Python FastAPI 路由 + 业务服务层
        ↓
【定时任务层】APScheduler 数据采集 / 推送调度
        ↓
【存储层】MySQL 8.0 + Redis 缓存
```

| 层级 | 技术选型 | 职责说明 |
|------|----------|----------|
| Web 前端 | FastAPI + Jinja2 + ECharts + TailwindCSS | 用户登录、页面渲染、前后端交互、图表可视化 |
| 后端引擎 | Python 3.11 + FastAPI | RESTful API、业务逻辑、用户管理 |
| 定时任务 | APScheduler | 数据采集调度、推送任务执行 |
| 数据库 | MySQL 8.0 | 持久化：用户信息、行情、财报、研报、AI缓存 |
| 缓存 | Redis | 热点数据缓存、API限流、任务队列、LLM上下文 |
| 部署 | Docker Compose | 容器化一键部署，环境一致性 |

### 1.2 数据流说明
1. APScheduler 定时任务盘后/轮询拉取公开数据源，清洗校验后写入 MySQL 全局数据表
2. 用户访问网页，FastAPI 直接读取已预处理好的数据渲染页面（避免实时计算）
3. 用户触发 AI 分析、自然语言问股 → 调用 LLM API 生成结果
4. 结果写入缓存/数据库，返回给前端展示
5. 定时任务遍历所有用户自选股，批量生成复盘报告，执行多渠道推送

### 1.3 扩展性设计规范
1. 所有能力统一封装 RESTful API，前后端依靠接口通信
2. 数据源、推送渠道、大模型厂商均采用**适配器模式**，新增渠道无需重构核心代码
3. 数据库区分「全局共享数据表」和「用户私有数据表」，天然支持多租户
4. 预留接口：策略选股、历史回测、模拟交易、券商实盘对接，二期迭代直接扩展

---

## 二、数据库设计（MySQL）

### 2.1 用户私有数据表

```sql
-- 用户表 users
CREATE TABLE `users` (
  `user_id` int unsigned NOT NULL AUTO_INCREMENT,
  `username` varchar(50) NOT NULL COMMENT '登录账号',
  `password_hash` varchar(255) NOT NULL,
  `email` varchar(100) DEFAULT NULL,
  `user_level` tinyint NOT NULL DEFAULT '1' COMMENT '1免费用户 2付费用户',
  `status` tinyint NOT NULL DEFAULT '1' COMMENT '1正常 0禁用',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 用户自选股 user_watchlist
CREATE TABLE `user_watchlist` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `user_id` int unsigned NOT NULL,
  `stock_code` varchar(10) NOT NULL COMMENT '600519.SH格式',
  `remark` varchar(100) DEFAULT NULL COMMENT '用户备注',
  `sort` int NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_user_stock` (`user_id`,`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 用户推送配置 user_notify_config
CREATE TABLE `user_notify_config` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `user_id` int unsigned NOT NULL,
  `channel` varchar(20) NOT NULL COMMENT 'dingtalk/wecom/email',
  `webhook` varchar(500) DEFAULT NULL,
  `enable_daily_report` tinyint DEFAULT 1 COMMENT '每日复盘推送',
  `enable_price_alert` tinyint DEFAULT 1 COMMENT '价格预警',
  `enable_signal_alert` tinyint DEFAULT 0 COMMENT '技术指标信号推送',
  `alert_rules` json DEFAULT NULL COMMENT '自定义预警阈值',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_user_channel` (`user_id`,`channel`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 用户对话历史 user_chat_history
CREATE TABLE `user_chat_history` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` int unsigned NOT NULL,
  `stock_code` varchar(10) DEFAULT NULL,
  `question` text NOT NULL,
  `answer` text NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 2.2 全局市场共享数据表

```sql
-- 股票基础信息 stock_basic
CREATE TABLE `stock_basic` (
  `stock_code` varchar(10) NOT NULL,
  `stock_name` varchar(50) NOT NULL,
  `market` varchar(5) NOT NULL COMMENT 'SH/SZ/BJ',
  `industry` varchar(64) DEFAULT NULL,
  `concept` json DEFAULT NULL COMMENT '概念板块数组',
  `list_date` date DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 日线K线 stock_daily_kline（优化版：联合主键 + 按年分区）
CREATE TABLE `stock_daily_kline` (
  `stock_code` varchar(10) NOT NULL,
  `trade_date` date NOT NULL,
  `open` decimal(10,2) NOT NULL,
  `high` decimal(10,2) NOT NULL,
  `low` decimal(10,2) NOT NULL,
  `close` decimal(10,2) NOT NULL,
  `volume` bigint NOT NULL,
  `amount` decimal(18,2) NOT NULL,
  `turnover_rate` decimal(5,2) DEFAULT NULL,
  PRIMARY KEY (`stock_code`, `trade_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
PARTITION BY RANGE (YEAR(`trade_date`)) (
  PARTITION p2020 VALUES LESS THAN (2021),
  PARTITION p2021 VALUES LESS THAN (2022),
  PARTITION p2022 VALUES LESS THAN (2023),
  PARTITION p2023 VALUES LESS THAN (2024),
  PARTITION p2024 VALUES LESS THAN (2025),
  PARTITION p2025 VALUES LESS THAN (2026),
  PARTITION p2026 VALUES LESS THAN (2027),
  PARTITION pmax  VALUES LESS THAN MAXVALUE
);

-- 财务指标 stock_financial_indicator
CREATE TABLE `stock_financial_indicator` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `report_date` date NOT NULL COMMENT '财报期',
  `pe_ttm` decimal(10,2) DEFAULT NULL,
  `pb_lf` decimal(10,2) DEFAULT NULL,
  `ps_ttm` decimal(10,2) DEFAULT NULL,
  `peg` decimal(5,2) DEFAULT NULL,
  `total_mv` decimal(18,2) DEFAULT NULL,
  `roe_weighted` decimal(5,2) DEFAULT NULL,
  `gross_margin` decimal(5,2) DEFAULT NULL,
  `net_margin` decimal(5,2) DEFAULT NULL,
  `revenue_growth` decimal(8,2) DEFAULT NULL,
  `profit_growth` decimal(8,2) DEFAULT NULL,
  `debt_ratio` decimal(5,2) DEFAULT NULL,
  `goodwill_ratio` decimal(5,2) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_stock_report` (`stock_code`,`report_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- AI分析缓存表 stock_analysis_cache
CREATE TABLE `stock_analysis_cache` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `cache_date` date NOT NULL,
  `tech_score` tinyint DEFAULT NULL COMMENT '技术面评分0-100',
  `fund_score` tinyint DEFAULT NULL COMMENT '基本面评分0-100',
  `support_price` decimal(10,2) DEFAULT NULL,
  `pressure_price` decimal(10,2) DEFAULT NULL,
  `ai_report` text COMMENT 'AI个股决策报告',
  `risk_list` json DEFAULT NULL,
  `highlight_list` json DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_stock_cache_date` (`stock_code`,`cache_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 卖方研报表 research_reports
CREATE TABLE `research_reports` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `title` varchar(255) NOT NULL,
  `org_name` varchar(64) NOT NULL COMMENT '券商机构',
  `analyst` varchar(64) DEFAULT NULL,
  `publish_date` date NOT NULL,
  `rating` varchar(20) DEFAULT NULL COMMENT '买入/增持/中性/减持/卖出',
  `target_price` decimal(10,2) DEFAULT NULL,
  `source_pdf_url` varchar(512) DEFAULT NULL COMMENT '外部PDF链接',
  `ai_summary` text COMMENT 'AI自动摘要',
  `core_view` json DEFAULT NULL COMMENT '核心观点',
  `profit_forecast` json DEFAULT NULL COMMENT '盈利预测数据',
  `title_hash` varchar(32) DEFAULT NULL COMMENT '标题+机构+日期MD5，用于去重',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `stock_code` (`stock_code`),
  KEY `publish_date` (`publish_date`),
  UNIQUE KEY `idx_title_hash` (`title_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 新闻舆情表 stock_news（按年分区）
CREATE TABLE `stock_news` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `title` varchar(255) NOT NULL,
  `content` text DEFAULT NULL,
  `news_time` datetime NOT NULL,
  `source` varchar(32) DEFAULT NULL,
  `sentiment` tinyint DEFAULT 0 COMMENT '-1利空 0中性 1利好',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`, `news_time`),
  KEY `stock_code` (`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
PARTITION BY RANGE (YEAR(`news_time`)) (
  PARTITION p2025 VALUES LESS THAN (2026),
  PARTITION p2026 VALUES LESS THAN (2027),
  PARTITION pmax  VALUES LESS THAN MAXVALUE
);
```

---

## 三、模块详细需求与开发难度评估

### 3.1 底层数据底座模块

#### 数据源规划（免费优先，支持付费扩容）

| 数据类型 | 主数据源 | 备用数据源 | 更新频率 |
|----------|----------|------------|----------|
| 行情K线 | AkShare | Baostock | 盘后每日更新 |
| 财务指标、估值 | AkShare | Tushare免费积分版 | 财报发布后增量更新 |
| 新闻舆情 | 财联社/东方财富爬虫 | 雪球 | 5分钟轮询增量抓取 |
| 卖方研报 | AkShare东方财富研报接口 | 同花顺公开研报接口 | 每日盘后增量抓取 |

#### 采集策略
1. 增量抓取，避免全量刷新，节省带宽与算力
2. 多数据源自动降级，主源失效切换备用源（适配器模式）
3. 入库前数据校验，过滤异常脏数据
4. 数据源健康检查表，连续失败自动告警
5. 热点个股数据写入 Redis 缓存加速前端查询

### 3.2 技术面量化分析模块

一期实现范围：
1. 基础指标：MA、EMA、MACD、KDJ、RSI、BOLL、ATR、OBV、量比、换手率
2. 信号识别：金叉/死叉、超买超卖、放量突破、缩量回调
3. 自动计算支撑位、压力位
4. 市场情绪指标：涨跌家数、涨停数量、炸板率

实现方式：Python 使用 `pandas-ta` 批量计算，结果存入缓存表，前端直接读取展示。

### 3.3 基本面分析模块（对标芝士财富免费版）

展示维度：
1. 估值维度：PE(TTM)、PB、PS、PEG、估值历史分位、行业对比
2. 盈利能力：ROE、毛利率、净利率、营收/利润增速趋势图
3. 财务风险排雷：资产负债率、商誉、现金流、质押比例
4. 股东结构：北向资金、股东户数变动

### 3.4 卖方研报聚合模块（项目差异化亮点）

1. 每日增量抓取券商公开研报元数据
2. 调用大模型自动生成研报摘要、提取核心投资观点、盈利预测
3. 个股页面展示历史研报列表，按时间/机构/评级筛选
4. 统计机构一致预期、目标价均值
5. 版权合规：仅保存外链，不存储PDF原文

### 3.5 AI智能投研模块

#### 能力清单
1. **自然语言问股**：用户输入口语问题，系统自动拉取个股数据送入大模型生成回答
2. **AI个股决策仪表盘**：自动生成标准化报告（评分、结论、支撑压力、亮点、风险）
3. **舆情解读**：新闻自动情感打分，区分利好/利空/中性
4. **研报文本解读摘要**

#### 大模型接入方案（适配器模式）
- 云端免费：DeepSeek（开发测试）
- 云端付费：豆包Pro、GPT4o-mini（生产推荐）
- 本地部署：Ollama Qwen2-7B（隐私场景，二期）

#### 成本控制策略
- 简单意图（查价格、查PE）走规则引擎，不调 LLM
- AI 分析结果缓存 24 小时，同股同天不重复生成
- 每次 LLM 调用设 Token 上限
- 模型路由：简单任务用便宜模型，复杂分析用强模型

### 3.6 自选股定时复盘 & 消息推送

推送渠道：企业微信 Webhook / 钉钉 Webhook / Email

推送场景：
1. 每日收盘自选股批量复盘报告
2. 价格到达预警线提醒
3. 技术指标信号触发提醒
4. 个股新公告、新研报推送

实现：APScheduler + Redis 消息队列，异步执行，失败自动重试。

### 3.7 Web前端工作台

核心页面：
1. 大盘首页：指数概览、市场情绪、热点板块
2. 个股详情页：K线、技术指标、基本面面板、研报列表、舆情、AI投研报告
3. 自选股管理页面
4. AI对话问股页面
5. 个人中心：推送配置、预警规则设置

图表方案：ECharts 渲染 K 线、趋势图、资金柱状图，使用 dataZoom 懒加载。

---

## 四、API接口规范

### 内部 API（FastAPI 路由）

1. `/api/stock/analysis` - 生成个股 AI 分析报告
2. `/api/chat/query` - 自然语言问股接口
3. `/api/task/report` - 触发自选股复盘任务
4. `/api/push/send` - 手动推送测试消息
5. `/api/report/summary` - 研报 AI 摘要生成

### 前端页面路由

1. `/` - 大盘首页
2. `/stock/{code}` - 个股详情
3. `/watchlist` - 自选股管理
4. `/chat` - AI 问股对话
5. `/settings` - 个人设置

---

## 五、部署方案

### Docker Compose 一键部署

```bash
# 1. 克隆项目
git clone https://github.com/yueyoue/stockai-web.git
cd stockai-web

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入数据库密码、LLM API Key 等

# 3. 一键启动
docker compose up -d

# 4. 访问
# http://你的服务器IP
```

### 服务组成

| 容器 | 镜像 | 端口 | 说明 |
|------|------|------|------|
| stockai-backend | Python 3.11 + FastAPI | 8000 | 后端引擎 + 定时任务 |
| stockai-mysql | MySQL 8.0 | 3306 | 数据库 |
| stockai-redis | Redis 7 | 6379 | 缓存 |
| stockai-nginx | Nginx Alpine | 80 | 反向代理 + 静态资源 |

---

## 六、开发里程碑规划

### 阶段1：基础底座（3-4周）
- Docker Compose 部署环境搭建
- 用户注册登录系统
- Python 多源数据采集服务（AkShare + 适配器模式）
- 日线行情、基础财务数据入库
- K 线基础可视化展示（ECharts）

### 阶段2：核心业务（3-4周）
- 基本面完整模块开发（对标芝士财富）
- 卖方研报抓取与入库
- 基础技术指标计算（pandas-ta）
- 自选股管理、推送配置后台

### 阶段3：AI与推送（2-3周）
- 大模型对接封装（适配器模式）
- AI 个股决策仪表盘
- 自然语言对话问股
- 每日定时复盘推送、预警通知

### 阶段4：优化迭代（持续）
- 研报 AI 摘要、舆情情感分析
- 高级技术形态识别
- 性能优化、监控告警

### 二期预留扩展
- 策略条件选股
- 历史回测引擎
- 模拟交易
- APP / 小程序 API 预留

---

## 七、风险说明

1. 所有数据来自互联网公开接口，仅用于个人学习研究，不构成投资建议
2. 免费爬虫数据源随时可能改版、限流，代码必须完善异常捕获、多数据源兜底
3. LLM 大模型存在事实幻觉，AI 分析结果只能作为辅助参考
4. 卖方研报仅聚合公开元信息，禁止非法存储、分发研报 PDF 原文
5. VPS 部署注意爬虫频率，防止 IP 封禁
