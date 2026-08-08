# 📈 StockAI-Web - A股AI智能投研平台

一套多用户Web端A股智能投研辅助系统，提供行情可视化、技术量化、基本面诊断、AI自然语言问股、卖方研报聚合、自选股定时复盘推送。

## ✨ 核心功能

- 📊 **K线可视化** - ECharts 渲染，支持 MA/MACD/KDJ/RSI/BOLL 等技术指标
- 📋 **基本面分析** - PE/PB/ROE/毛利率/增速，对标芝士财富免费版
- 📑 **卖方研报聚合** - 券商研报自动抓取 + AI摘要提取（差异化亮点）
- 🤖 **AI智能问股** - 自然语言对话，自动生成个股决策仪表盘
- ⭐ **自选股管理** - 独立自选股、预警规则、定时复盘推送
- 📢 **多渠道推送** - 钉钉/企业微信/Email

## 🏗️ 技术栈

| 组件 | 技术 |
|------|------|
| 后端 | Python 3.11 + FastAPI |
| 前端 | Jinja2 模板 + ECharts + TailwindCSS |
| 数据库 | MySQL 8.0 |
| 缓存 | Redis 7 |
| 代理 | Nginx |
| 部署 | Docker Compose（镜像拉取，无需本地构建） |

---

## 🚀 一键部署

### 方式一：一键安装脚本（推荐）

SSH 登录你的服务器，复制粘贴执行：

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/yueyoue/stockai-web/main/install.sh)"
```

脚本会自动完成：克隆项目 → 生成配置文件 → 拉取镜像 → 启动服务。

### 方式二：手动部署

```bash
# 1. 克隆项目
git clone https://github.com/yueyoue/stockai-web.git && cd stockai-web

# 2. 生成配置文件
cp .env.example .env

# 3. 修改密码（必改，两项保持一致）
sed -i 's/MYSQL_ROOT_PASSWORD=.*/MYSQL_ROOT_PASSWORD=StockAI@2026/' .env
sed -i 's/DB_PASSWORD=.*/DB_PASSWORD=StockAI@2026/' .env
sed -i 's/SECRET_KEY=.*/SECRET_KEY=stockai_'"$(openssl rand -hex 16)"'/' .env

# 4. 启动
docker compose up -d
```

### 方式三：docker-compose.yml 直接用

不想克隆仓库？创建一个目录，放两个文件就行：

**docker-compose.yml:**
```yaml
services:
  mysql:
    image: mysql:8.0
    container_name: stockai-mysql
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: StockAI@2026
      MYSQL_DATABASE: stockai
      MYSQL_CHARACTER_SET_SERVER: utf8mb4
    ports:
      - "3307:3306"
    volumes:
      - mysql_data:/var/lib/mysql
      - ./init.sql:/docker-entrypoint-initdb.d/01-init.sql
    command: --default-authentication-plugin=mysql_native-password --innodb-buffer-pool-size=256M
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 10s
      timeout: 5s
      retries: 10

  redis:
    image: redis:7-alpine
    container_name: stockai-redis
    restart: unless-stopped
    volumes:
      - redis_data:/data

  backend:
    image: ghcr.io/yueyoue/stockai-web:latest
    container_name: stockai-backend
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      - DB_HOST=mysql
      - DB_PORT=3306
      - DB_NAME=stockai
      - DB_USER=root
      - DB_PASSWORD=StockAI@2026
      - REDIS_HOST=redis
      - REDIS_PORT=6379
      - SECRET_KEY=stockai_random_secret_key_change_me
    volumes:
      - ./logs:/app/logs
      - ./data:/app/data
    depends_on:
      mysql:
        condition: service_healthy

  nginx:
    image: nginx:alpine
    container_name: stockai-nginx
    restart: unless-stopped
    ports:
      - "9000:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf
    depends_on:
      - backend

volumes:
  mysql_data:
  redis_data:
```

然后下载两个配置文件启动：

```bash
# 下载配置文件
curl -fsSL https://raw.githubusercontent.com/yueyoue/stockai-web/main/sql/init.sql -o init.sql
curl -fsSL https://raw.githubusercontent.com/yueyoue/stockai-web/main/nginx/nginx.conf -o nginx.conf

# 启动
docker compose up -d
```

### 访问

浏览器打开：`http://你的服务器IP:9000`

### 自定义端口

修改 `.env` 或 `docker-compose.yml` 中的端口映射：

```bash
WEB_PORT=9000        # Web界面端口
APP_PORT=8000        # 后端API端口
MYSQL_PORT=3307      # MySQL端口
```

---

## 🔧 常用命令

```bash
# 启动
docker compose up -d

# 停止
docker compose down

# 重启
docker compose restart

# 更新到最新版本
docker compose pull && docker compose up -d

# 查看日志
docker compose logs -f backend
docker compose logs -f mysql

# 进入容器
docker compose exec backend bash
docker compose exec mysql mysql -uroot -p stockai

# 备份数据库
docker compose exec mysql mysqldump -uroot -p stockai > backup_$(date +%Y%m%d).sql

# 恢复数据库
docker compose exec -T mysql mysql -uroot -p stockai < backup.sql
```

---

## 📁 项目结构

```
stockai-web/
├── docker-compose.yml          # 一键部署
├── install.sh                  # 一键安装脚本
├── Dockerfile                  # 镜像定义（GitHub Actions 自动构建）
├── requirements.txt            # Python 依赖
├── .env                        # 环境变量（自动生成，不要提交到 Git）
├── .env.example                # 环境变量模板
├── run.py                      # 启动入口
├── sql/init.sql                # 数据库初始化
├── nginx/nginx.conf            # Nginx 配置
├── app/                        # 应用代码
│   ├── main.py                 # FastAPI 主应用
│   ├── config.py               # 配置
│   ├── database.py             # 数据库
│   ├── routers/                # API 路由
│   ├── services/               # 业务逻辑
│   ├── templates/              # 前端页面
│   └── static/                 # 静态资源
├── DEV_DOC.md                  # 开发文档
└── PROGRESS.md                 # 开发进度
```

---

## 🗺️ 开发路线

- [x] 项目骨架 + Docker Compose 部署
- [ ] 阶段1：数据采集 + K线可视化
- [ ] 阶段2：基本面 + 技术指标 + 研报
- [ ] 阶段3：AI问股 + 推送系统
- [ ] 阶段4：优化迭代

---

## ⚠️ 免责声明

- 所有数据来自互联网公开接口，仅用于个人学习研究
- 不构成任何投资建议
- AI分析结果存在幻觉，仅供参考

## 📄 许可证

MIT License
