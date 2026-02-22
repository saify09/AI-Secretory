#!/usr/bin/env bash
# Run the agent worker in a separate terminal
set -e

cd "$(dirname "$0")/.."
source .venv/bin/activate 2>/dev/null || true

export REDIS_URL=redis://localhost:6379
export DATABASE_URL=postgresql+asyncpg://execai:execai_password@localhost:5432/execai
export ENVIRONMENT=development

echo "Starting ExecAI Agent Worker..."
python -m app.workers.agent_worker
