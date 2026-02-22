#!/usr/bin/env bash
# ════════════════════════════════════════════════════════════════
#  ExecAI — Local Development Startup Script
# ════════════════════════════════════════════════════════════════
set -e

BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}"
echo "╔══════════════════════════════════════════════════╗"
echo "║         ExecAI — Local Development Setup        ║"
echo "╚══════════════════════════════════════════════════╝"
echo -e "${NC}"

# ── Check prerequisites ──────────────────────────────────────────
echo -e "${YELLOW}Checking prerequisites...${NC}"

if ! command -v docker &> /dev/null; then
    echo -e "${RED}✗ Docker not found. Install from https://docker.com${NC}"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null 2>&1; then
    echo -e "${RED}✗ Docker Compose not found.${NC}"
    exit 1
fi

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 not found.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Prerequisites OK${NC}"

# ── Setup .env ───────────────────────────────────────────────────
if [ ! -f .env ]; then
    echo -e "${YELLOW}Creating .env from .env.example...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ .env created — edit it to add your API keys${NC}"
else
    echo -e "${GREEN}✓ .env already exists${NC}"
fi

# ── Python virtual environment ───────────────────────────────────
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}Creating Python virtual environment...${NC}"
    python3 -m venv .venv
fi

echo -e "${YELLOW}Activating venv and installing dependencies...${NC}"
source .venv/bin/activate
pip install --quiet -r requirements.txt
echo -e "${GREEN}✓ Python dependencies installed${NC}"

# ── Start infrastructure ─────────────────────────────────────────
echo -e "${YELLOW}Starting Docker infrastructure (Redis, Postgres, n8n, Grafana)...${NC}"
docker compose -f docker/docker-compose.yml up -d redis postgres n8n prometheus grafana

echo -e "${YELLOW}Waiting for services to be healthy...${NC}"
sleep 5

# Check Redis
for i in {1..10}; do
    if docker exec execai_redis redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis is ready${NC}"
        break
    fi
    sleep 2
done

echo -e ""
echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Infrastructure is running!${NC}"
echo -e "${GREEN}════════════════════════════════════════════════════${NC}"
echo -e ""
echo -e "  ${BLUE}Services:${NC}"
echo -e "  • Redis:      localhost:6379"
echo -e "  • Postgres:   localhost:5432"
echo -e "  • n8n:        http://localhost:5678  (admin/changeme123)"
echo -e "  • Prometheus: http://localhost:9090"
echo -e "  • Grafana:    http://localhost:3001  (admin/admin)"
echo -e ""
echo -e "  ${BLUE}Starting FastAPI...${NC}"
echo -e "  • API:        http://localhost:8000"
echo -e "  • Docs:       http://localhost:8000/docs"
echo -e "  • Health:     http://localhost:8000/health/live"
echo -e ""
echo -e "  Press Ctrl+C to stop the API server"
echo -e ""

# ── Start FastAPI ────────────────────────────────────────────────
source .venv/bin/activate
export $(grep -v '^#' .env | xargs -d '\n' 2>/dev/null || true)
export REDIS_URL=redis://localhost:6379
export DATABASE_URL=postgresql+asyncpg://execai:execai_password@localhost:5432/execai
export N8N_WEBHOOK_URL=http://localhost:5678
export ENVIRONMENT=development

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
