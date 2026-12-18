#!/usr/bin/env bash
# Deploy the API to Cloud Run (europe-west4), building remotely with Cloud Build.
# Prereqs: gcloud auth login; a project with billing; secrets created (see docs/runbook.md, Week 6).
#   GCP_PROJECT=<project-id> ./deploy/cloudrun.sh
set -euo pipefail
: "${GCP_PROJECT:?set GCP_PROJECT}"
REGION="${REGION:-europe-west4}"
SERVICE="${SERVICE:-resolveloop-api}"

gcloud run deploy "$SERVICE" \
  --project "$GCP_PROJECT" --region "$REGION" \
  --source . \
  --min-instances 0 --max-instances 2 \
  --cpu 1 --memory 1Gi --timeout 120 \
  --allow-unauthenticated \
  --set-env-vars "ARIZE_PROJECT_NAME=resolveloop,OPENROUTER_BASE_URL=https://openrouter.ai/api/v1" \
  --set-secrets "OPENROUTER_API_KEY=openrouter-api-key:latest,ARIZE_SPACE_ID=arize-space-id:latest,ARIZE_API_KEY=arize-api-key:latest,DATABASE_URL=database-url:latest,DATABASE_URL_RO=database-url-ro:latest,RESOLVELOOP_API_KEY=resolveloop-api-key:latest"
# --allow-unauthenticated: the service is public but every endpoint except /healthz
# requires the X-API-Key header (RESOLVELOOP_API_KEY).
