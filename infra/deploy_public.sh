#!/usr/bin/env bash
# One-command Ubuntu EC2 Docker Compose deployment helper for KL University Campus Helpdesk
# Usage on EC2: bash infra/deploy_public.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [[ ! -f "infra/.env" ]]; then
  echo "ERROR: infra/.env not found. Securely copy it via scp before running this script."
  echo "Example: scp -i key.pem infra/.env ubuntu@<EC2_IP>:~/Campus-helpdesk-ai/infra/.env"
  exit 1
fi

echo "[1/4] Validating Docker Compose configuration..."
docker compose -f infra/docker-compose.yml config -q

echo "[2/4] Building and starting microservices (private campus_net + public :80 gateway)..."
docker compose -f infra/docker-compose.yml up -d --build

echo "[3/4] Waiting for gateway health..."
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1/nginx-health >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "[4/4] Service status:"
docker compose -f infra/docker-compose.yml ps
echo ""
echo "Gateway /api/health:"
curl -s http://127.0.0.1/api/health || true
echo ""
echo "Deployment complete. Tear down after demo with: docker compose -f infra/docker-compose.yml down -v"
