#!/bin/bash
# Runs ON the host (sent by ssm-deploy.sh): write .env from SSM, pull the new images, restart.
# Usage: deploy.sh <region> <parameters-path> <api-image> <web-image> <site-host>
set -euo pipefail
REGION=$1 PARAMS=$2 API_IMAGE=$3 WEB_IMAGE=$4 SITE_HOST=$5
cd /opt/tickets

param() { aws ssm get-parameter --region "$REGION" --with-decryption --name "$PARAMS/$1" --query Parameter.Value --output text; }

umask 077 # .env holds secrets: root-only
cat > .env <<ENV
API_IMAGE=$API_IMAGE
WEB_IMAGE=$WEB_IMAGE
SITE_HOST=$SITE_HOST
POSTGRES_PASSWORD=$(param postgres_password)
JWT_SECRET=$(param jwt_secret)
ENV

aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${API_IMAGE%%/*}"
docker compose pull --quiet
docker compose up -d --remove-orphans --wait --wait-timeout 300 # migrations run as the api container starts
docker image prune -f >/dev/null
docker compose ps --format "table {{.Service}}\t{{.Status}}"
