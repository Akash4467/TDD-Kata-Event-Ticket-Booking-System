#!/bin/bash
# Deploys to the host through SSM Run Command (no SSH): ships docker-compose.prod.yml and
# deploy.sh, runs deploy.sh, waits and prints its output. Used by the deploy workflow and by hand.
# Usage: ssm-deploy.sh <instance-id> <region> <parameters-path> <api-image> <web-image> <site-host>
set -euo pipefail
INSTANCE=$1 REGION=$2 PARAMS=$3 API_IMAGE=$4 WEB_IMAGE=$5 SITE_HOST=$6
HERE=$(cd "$(dirname "$0")" && pwd)

# base64 keeps the files free of quotes and newlines, so the JSON below needs no escaping.
COMPOSE=$(base64 -w0 "$HERE/docker-compose.prod.yml")
SCRIPT=$(base64 -w0 "$HERE/deploy.sh")
cat > "$HERE/.ssm-command.json" <<JSON
{"commands":[
 "mkdir -p /opt/tickets",
 "echo $COMPOSE | base64 -d > /opt/tickets/docker-compose.yml",
 "echo $SCRIPT | base64 -d > /opt/tickets/deploy.sh",
 "bash /opt/tickets/deploy.sh $REGION $PARAMS $API_IMAGE $WEB_IMAGE $SITE_HOST"
],"executionTimeout":["900"]}
JSON

COMMAND_ID=$(aws ssm send-command --region "$REGION" --instance-ids "$INSTANCE" \
  --document-name AWS-RunShellScript --comment "deploy $(basename "$API_IMAGE")" \
  --parameters "file://$HERE/.ssm-command.json" --query Command.CommandId --output text)
rm -f "$HERE/.ssm-command.json"
echo "SSM command $COMMAND_ID"

# `aws ssm wait` gives up after 100 s; a first deploy pulls Elasticsearch, so poll up to 15 min.
for _ in $(seq 180); do
  STATUS=$(aws ssm get-command-invocation --region "$REGION" --command-id "$COMMAND_ID" \
    --instance-id "$INSTANCE" --query Status --output text 2>/dev/null || echo Pending)
  case $STATUS in Pending | InProgress | Delayed) sleep 5 ;; *) break ;; esac
done

aws ssm get-command-invocation --region "$REGION" --command-id "$COMMAND_ID" --instance-id "$INSTANCE" \
  --query "[StandardOutputContent, StandardErrorContent]" --output text
echo "Deploy status: $STATUS"
[ "$STATUS" = Success ]
