#!/usr/bin/env bash
# Live demo on Cloud Run (europe-west4, CPU, min instances 0) with a hosted Postgres (Neon).
# Runbook: docs/runbook.md.
#
#   ./deploy/cloudrun.sh setup     # Secret Manager API, runtime service account (once)
#   ./deploy/cloudrun.sh secrets   # .env + .env.neon -> Secret Manager (values never printed)
#   ./deploy/cloudrun.sh build     # API image via Cloud Build (uploads deploy/api.gcloudignore set)
#   ./deploy/cloudrun.sh deploy    # Cloud Run service from that image; prints the URL
#   ./deploy/cloudrun.sh down      # delete the service (the database and secrets stay)
#
# Prereqs: `uv run python -m resolveloop.db.provision --admin-url "$NEON_DATABASE_URL"
# --out .env.neon` (schema, RLS, the 40 synthetic scenarios, policy embeddings), and the
# build identity from `deploy/distill.sh setup` (resolveloop-build).
set -euo pipefail
PROJECT="${PROJECT:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${REGION:-europe-west4}"
SERVICE="${SERVICE:-resolveloop-api}"
IMAGE="$REGION-docker.pkg.dev/$PROJECT/resolveloop/api:${TAG:-$(git rev-parse --short HEAD)}"
SA="resolveloop-api@$PROJECT.iam.gserviceaccount.com"
BUILD_SA="resolveloop-build@$PROJECT.iam.gserviceaccount.com"
SECRETS=(openrouter-api-key arize-space-id arize-api-key resolveloop-api-key database-url database-url-ro)

envval() {  # envval FILE KEY -> value (empty if missing)
  [ -f "$1" ] && grep -E "^$2=" "$1" | tail -1 | cut -d= -f2- || true
}

put_secret() {  # put_secret NAME VALUE: create if needed, add a version, value via stdin only
  gcloud secrets describe "$1" --project "$PROJECT" >/dev/null 2>&1 || \
    gcloud secrets create "$1" --project "$PROJECT" --replication-policy user-managed \
      --locations "$REGION" >/dev/null
  printf %s "$2" | gcloud secrets versions add "$1" --project "$PROJECT" --data-file=- >/dev/null
  gcloud secrets add-iam-policy-binding "$1" --project "$PROJECT" \
    --member "serviceAccount:$SA" --role roles/secretmanager.secretAccessor >/dev/null
  echo "secret $1: new version"
}

case "${1:-}" in
  setup)
    gcloud services enable secretmanager.googleapis.com --project "$PROJECT"
    gcloud iam service-accounts create resolveloop-api --project "$PROJECT" \
      --display-name "ResolveLoop API (Cloud Run runtime)" || true ;;
  secrets)
    [ -f .env.neon ] || { echo "missing .env.neon: run resolveloop.db.provision first"; exit 1; }
    key="$(envval .env.live RESOLVELOOP_API_KEY)"
    if [ -z "$key" ]; then  # the demo's API key: generated once, kept in gitignored .env.live
      key="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
      printf 'RESOLVELOOP_API_KEY=%s\n' "$key" >> .env.live; chmod 600 .env.live
      echo "generated the live API key into .env.live"
    fi
    put_secret openrouter-api-key "$(envval .env OPENROUTER_API_KEY)"
    put_secret arize-space-id "$(envval .env ARIZE_SPACE_ID)"
    put_secret arize-api-key "$(envval .env ARIZE_API_KEY)"
    put_secret resolveloop-api-key "$key"
    put_secret database-url "$(envval .env.neon DATABASE_URL)"
    put_secret database-url-ro "$(envval .env.neon DATABASE_URL_RO)" ;;
  build)
    gcloud builds submit --project "$PROJECT" --region "$REGION" \
      --service-account "projects/$PROJECT/serviceAccounts/$BUILD_SA" \
      --ignore-file deploy/api.gcloudignore \
      --config deploy/api.cloudbuild.yaml --substitutions "_IMAGE=$IMAGE" . ;;
  deploy)
    sets=""; for s in "${SECRETS[@]}"; do
      sets+="$(echo "$s" | tr 'a-z-' 'A-Z_')=$s:latest,"; done
    gcloud run deploy "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --image "$IMAGE" --service-account "$SA" \
      --min-instances 0 --max-instances 2 --concurrency 8 \
      --cpu 1 --memory 2Gi --timeout 120 \
      --allow-unauthenticated \
      --set-env-vars "ARIZE_PROJECT_NAME=resolveloop-live,OPENROUTER_BASE_URL=https://openrouter.ai/api/v1" \
      --set-secrets "${sets%,}"
    url="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --format 'value(status.url)')"
    grep -q '^LIVE_URL=' .env.live 2>/dev/null || printf 'LIVE_URL=%s\n' "$url" >> .env.live
    echo "$url" ;;
  down)
    gcloud run services delete "$SERVICE" --project "$PROJECT" --region "$REGION" --quiet ;;
  *) sed -n '2,14p' "$0"; exit 1 ;;
esac
# --allow-unauthenticated: the service is public, but every endpoint except /health requires
# the X-API-Key header (RESOLVELOOP_API_KEY), and the OpenRouter key has a hard spend limit.
