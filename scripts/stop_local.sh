#!/usr/bin/env bash
echo "Stopping ExecAI Docker services..."
cd "$(dirname "$0")/.."
docker compose -f docker/docker-compose.yml down
echo "✓ All services stopped"
