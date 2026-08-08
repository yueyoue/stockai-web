#!/bin/bash
# ============================================
# StockAI-Web 一键安装脚本
# 用法: bash install.sh
# ============================================

set -e

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}"
echo "  📈 StockAI-Web 安装脚本"
echo "  A股AI智能投研平台"
echo "================================${NC}"
echo ""

# ------------------------------------------
# 1. 检查 Docker
# ------------------------------------------
echo -e "${YELLOW}[1/5] 检查 Docker 环境...${NC}"

if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker 未安装，正在自动安装...${NC}"
    curl -fsSL https://get.docker.com | sh
    sudo systemctl start docker
    sudo systemctl enable docker
    sudo usermod -aG docker $USER
    echo -e "${GREEN}✅ Docker 安装完成${NC}"
else
    echo -e "${GREEN}✅ Docker 已安装: $(docker --version)${NC}"
fi

if ! docker compose version &> /dev/null; then
    echo -e "${RED}❌ Docker Compose 未安装${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Docker Compose: $(docker compose version)${NC}"
echo ""

# ------------------------------------------
# 2. 克隆项目
# ------------------------------------------
INSTALL_DIR="${1:-$HOME/stockai-web}"
echo -e "${YELLOW}[2/5] 安装目录: ${INSTALL_DIR}${NC}"

if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}⚠️  目录已存在，拉取最新代码...${NC}"
    cd "$INSTALL_DIR"
    git pull origin main
else
    git clone https://github.com/yueyoue/stockai-web.git "$INSTALL_DIR"
    cd "$INSTALL_DIR"
fi
echo ""

# ------------------------------------------
# 3. 生成配置文件
# ------------------------------------------
echo -e "${YELLOW}[3/5] 生成配置文件...${NC}"

if [ ! -f .env ]; then
    cp .env.example .env

    # 自动生成随机密码和密钥
    DB_PASS="StockAI_$(openssl rand -hex 8)"
    SECRET="stockai_$(openssl rand -hex 16)"

    sed -i "s/MYSQL_ROOT_PASSWORD=.*/MYSQL_ROOT_PASSWORD=${DB_PASS}/" .env
    sed -i "s/DB_PASSWORD=.*/DB_PASSWORD=${DB_PASS}/" .env
    sed -i "s/SECRET_KEY=.*/SECRET_KEY=${SECRET}/" .env

    echo -e "${GREEN}✅ 配置文件已生成${NC}"
    echo -e "${YELLOW}   数据库密码: ${DB_PASS}${NC}"
    echo -e "${YELLOW}   如需修改 LLM API Key，请编辑 .env 文件${NC}"
else
    echo -e "${GREEN}✅ 配置文件已存在，跳过${NC}"
fi
echo ""

# ------------------------------------------
# 4. 拉取镜像
# ------------------------------------------
echo -e "${YELLOW}[4/5] 拉取 Docker 镜像...${NC}"
docker compose pull
echo ""

# ------------------------------------------
# 5. 启动服务
# ------------------------------------------
echo -e "${YELLOW}[5/5] 启动服务...${NC}"
docker compose up -d

echo ""
echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}  ✅ 安装完成！${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo -e "  🌐 访问地址: ${BLUE}http://$(hostname -I | awk '{print $1}'):9000${NC}"
echo -e "  📁 安装目录: ${INSTALL_DIR}"
echo ""
echo -e "  常用命令:"
echo -e "    启动: ${BLUE}cd ${INSTALL_DIR} && docker compose up -d${NC}"
echo -e "    停止: ${BLUE}cd ${INSTALL_DIR} && docker compose down${NC}"
echo -e "    日志: ${BLUE}cd ${INSTALL_DIR} && docker compose logs -f backend${NC}"
echo -e "    更新: ${BLUE}cd ${INSTALL_DIR} && docker compose pull && docker compose up -d${NC}"
echo ""
echo -e "  如需配置 LLM API Key（AI问股功能）:"
echo -e "    ${BLUE}nano ${INSTALL_DIR}/.env${NC}"
echo -e "    修改 LLM_API_KEY=你的Key"
echo ""
