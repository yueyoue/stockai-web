# 📈 StockAI-Web - A股AI智能投研平台

一套多用户Web端A股智能投研辅助系统，提供行情可视化、技术量化、基本面诊断、AI自然语言问股、卖方研报聚合、自选股定时复盘推送。

## ✨ 核心功能

- 📊 **K线可视化** - ECharts 渲染，支持 MA/MACD/KDJ/RSI/BOLL 等技术指标
- 📋 **基本面分析** - PE/PB/ROE/毛利率/增速，对标芝士财富免费版
- 📑 **卖方研报聚合** - 券商研报自动抓取 + AI摘要提取（差异化亮点）
- 🤖 **AI智能问股** - 自然语言对话，自动生成个股决策仪表盘
- ⭐ **自选股管理** - 独立自选股、预警规则、定时复盘推送
- 📢 **多渠道推送** - 钉钉/企业微信/Email 站内信

## 🏗️ 技术栈

| 组件 | 技术 |
|------|------|
| 后端 | Python 3.11 + FastAPI |
| 前端 | Jinja2 模板 + ECharts + TailwindCSS |
| 数据库 | MySQL 8.0 |
| 缓存 | Redis 7 |
| 代理 | Nginx |
| 部署 | Docker Compose |

## 🚀 一键部署（Docker Compose）

### 前置要求

- Docker 20.10+
- Docker Compose v2+
- 至少 2GB 内存

### 安装步骤

#### 1. 克隆项目

```bash
git clone https://github.com/yueyoue/stockai-web.git
cd stockai-web
```

#### 2. 配置环境变量

```bash
cp .env.example .env
nano .env
```

修改以下关键配置：

```bash
# 数据库密码（必须修改）
MYSQL_ROOT_PASSWORD=你的数据库密码
DB_PASSWORD=你的数据库密码

# LLM API Key（AI功能需要）
LLM_API_KEY=你的DeepSeek_API_Key

# 网站密钥（必须修改）
SECRET_KEY=随机字符串
```

#### 3. 一键启动

```bash
docker compose up -d
```

首次启动需要下载镜像和构建，根据网络速度约 5-15 分钟。

#### 4. 访问

浏览器打开：`http://你的服务器IP:9000`

### 服务端口

| 服务 | 端口 | 说明 |
|------|------|------|
| Web 界面 | 9000 | 主入口（Nginx） |
| 后端 API | 8000 | FastAPI（内部） |
| MySQL | 3307 | 数据库（可选外部访问） |
| Redis | 6379 | 缓存（可选外部访问） |

## 📁 项目结构

```
stockai-web/
├── docker-compose.yml          # Docker Compose 编排
├── Dockerfile                  # Python 后端镜像
├── requirements.txt            # Python 依赖
├── .env                        # 环境变量（不要提交到 Git）
├── run.py                      # 启动入口
├── sql/
│   └── init.sql                # 数据库初始化（首次自动执行）
├── nginx/
│   └── nginx.conf              # Nginx 反向代理配置
├── app/
│   ├── main.py                 # FastAPI 主应用
│   ├── config.py               # 配置管理
│   ├── database.py             # 数据库连接
│   ├── routers/                # API 路由
│   │   ├── auth.py             # 认证
│   │   ├── stock.py            # 行情
│   │   ├── watchlist.py        # 自选股
│   │   └── chat.py             # AI问股
│   ├── services/               # 业务逻辑
│   ├── models/                 # 数据模型
│   ├── tasks/                  # 定时任务
│   ├── templates/              # Jinja2 前端页面
│   └── static/                 # 静态资源
├── DEV_DOC.md                  # 开发文档
└── PROGRESS.md                 # 开发进度
```

## 🔧 常用命令

```bash
# 启动
docker compose up -d

# 停止
docker compose down

# 重启（更新代码后）
docker compose down && docker compose up -d --build

# 查看日志
docker compose logs -f backend      # Python后端
docker compose logs -f mysql        # 数据库
docker compose logs -f nginx        # Nginx

# 进入 Python 容器调试
docker compose exec backend bash

# 进入 MySQL 命令行
docker compose exec mysql mysql -uroot -p stockai

# 备份数据库
docker compose exec mysql mysqldump -uroot -p stockai > backup_$(date +%Y%m%d).sql

# 恢复数据库
docker compose exec -T mysql mysql -uroot -p stockai < backup_20260808.sql
```

## 📊 数据库设计

- **用户表** - 多用户账户体系
- **自选股表** - 独立自选股管理
- **K线表** - 按年分区，联合主键优化查询
- **财务指标表** - PE/PB/ROE/毛利率等
- **研报表** - 含去重机制（title_hash）
- **新闻舆情表** - 按年分区
- **AI缓存表** - 分析结果缓存

详细建表语句见 `sql/init.sql`。

## 🗺️ 开发路线

- [x] 项目骨架搭建
- [x] Docker Compose 部署
- [ ] 阶段1：数据采集 + K线可视化
- [ ] 阶段2：基本面 + 技术指标 + 研报
- [ ] 阶段3：AI问股 + 推送系统
- [ ] 阶段4：优化迭代

详见 [PROGRESS.md](PROGRESS.md)

## ⚠️ 免责声明

- 所有数据来自互联网公开接口，仅用于个人学习研究
- 不构成任何投资建议
- AI分析结果存在幻觉，仅供参考
- 研报仅聚合公开元信息，不存储PDF原文

## 📄 许可证

MIT License
