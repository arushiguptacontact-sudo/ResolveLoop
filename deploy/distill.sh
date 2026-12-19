#!/usr/bin/env bash
# Week 5 on GCP: build the training image, run one LoRA job per candidate model on an L4,
# then serve the winner with vLLM on Cloud Run (L4, min instances 0). ADR 0006.
#
#   PROJECT=my-project ./deploy/distill.sh setup         # bucket, repo, service account
#   PROJECT=my-project ./deploy/distill.sh upload        # train/val sets -> bucket (private)
#   PROJECT=my-project ./deploy/distill.sh build         # training image via Cloud Build
#   PROJECT=my-project ./deploy/distill.sh train llama3b unsloth/Llama-3.2-3B-Instruct
#   PROJECT=my-project ./deploy/distill.sh train nemo4b  nvidia/Nemotron-Mini-4B-Instruct
#   PROJECT=my-project ./deploy/distill.sh results       # val metrics of every run
#   PROJECT=my-project ./deploy/distill.sh serve llama3b # vLLM service for the chosen run
#   PROJECT=my-project ./deploy/distill.sh down          # delete the service (stop all cost)
set -euo pipefail
: "${PROJECT:?set PROJECT}"
REGION="${REGION:-europe-west4}"
BUCKET="${BUCKET:-$PROJECT-resolveloop-distill}"
REPO="resolveloop"
IMAGE="$REGION-docker.pkg.dev/$PROJECT/$REPO/distill-train:latest"
SA="resolveloop-distill@$PROJECT.iam.gserviceaccount.com"
BUILD_SA="resolveloop-build@$PROJECT.iam.gserviceaccount.com"
SERVICE="resolveloop-triage"

case "${1:-}" in
  setup)
    gcloud storage buckets create "gs://$BUCKET" --project "$PROJECT" --location "$REGION" \
      --uniform-bucket-level-access --public-access-prevention || true
    gcloud artifacts repositories create "$REPO" --project "$PROJECT" --location "$REGION" \
      --repository-format docker || true
    gcloud iam service-accounts create resolveloop-distill --project "$PROJECT" || true
    gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
      --member "serviceAccount:$SA" --role roles/storage.objectAdmin
    # Dedicated build identity (new projects no longer give Cloud Build's default account
    # storage access, and we don't widen the default account): read the build-source
    # bucket, push to our repo, write logs. Nothing else.
    gcloud iam service-accounts create resolveloop-build --project "$PROJECT" || true
    gcloud storage buckets create "gs://${PROJECT}_cloudbuild" --project "$PROJECT" \
      --location "$REGION" --uniform-bucket-level-access || true
    gcloud storage buckets add-iam-policy-binding "gs://${PROJECT}_cloudbuild" \
      --member "serviceAccount:$BUILD_SA" --role roles/storage.objectViewer
    gcloud artifacts repositories add-iam-policy-binding "$REPO" --project "$PROJECT" \
      --location "$REGION" --member "serviceAccount:$BUILD_SA" --role roles/artifactregistry.writer
    gcloud projects add-iam-policy-binding "$PROJECT" \
      --member "serviceAccount:$BUILD_SA" --role roles/logging.logWriter --condition None ;;
  upload)
    gcloud storage cp data/distill/train.jsonl data/distill/val.jsonl "gs://$BUCKET/data/" ;;
  build)
    gcloud builds submit --project "$PROJECT" --region "$REGION" \
      --service-account "projects/$PROJECT/serviceAccounts/$BUILD_SA" \
      --config distill/train/cloudbuild.yaml --substitutions "_IMAGE=$IMAGE" . ;;
  train)
    NAME="$2"; BASE="$3"
    # /data and /out are links into the mounted bucket (read-only data, writable runs).
    gcloud run jobs deploy "distill-$NAME" --project "$PROJECT" --region "$REGION" \
      --image "$IMAGE" --service-account "$SA" \
      --gpu 1 --gpu-type nvidia-l4 --no-gpu-zonal-redundancy --cpu 8 --memory 32Gi \
      --task-timeout 2h --max-retries 0 \
      --add-volume "name=data,type=cloud-storage,bucket=$BUCKET,readonly=true" \
      --add-volume-mount "volume=data,mount-path=/bucket-ro" \
      --add-volume "name=out,type=cloud-storage,bucket=$BUCKET" \
      --add-volume-mount "volume=out,mount-path=/bucket" \
      --command bash \
      --args "-c,mkdir -p /bucket/runs && ln -s /bucket-ro/data /data && ln -s /bucket/runs /out && bash entrypoint.sh $BASE $NAME"
    gcloud run jobs execute "distill-$NAME" --project "$PROJECT" --region "$REGION" --wait ;;
  results)
    for f in $(gcloud storage ls "gs://$BUCKET/runs/*/val_metrics.json"); do
      gcloud storage cat "$f"; echo; done ;;
  serve)
    NAME="$2"
    : "${VLLM_API_KEY:?set VLLM_API_KEY (any long random string; the agent sends it)}"
    gcloud run deploy "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --image vllm/vllm-openai:latest --service-account "$SA" \
      --gpu 1 --gpu-type nvidia-l4 --no-gpu-zonal-redundancy --cpu 8 --memory 32Gi \
      --min-instances 0 --max-instances 1 --concurrency 16 --timeout 600 \
      --no-cpu-throttling --port 8000 --allow-unauthenticated \
      --add-volume "name=models,type=cloud-storage,bucket=$BUCKET,readonly=true" \
      --add-volume-mount "volume=models,mount-path=/models" \
      --set-env-vars "VLLM_API_KEY=$VLLM_API_KEY" \
      --args "--model=/models/runs/$NAME/merged,--served-model-name=ferrow/triage-$NAME,--max-model-len=4096,--gpu-memory-utilization=0.90"
    gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --format 'value(status.url)' ;;
  down)
    gcloud run services delete "$SERVICE" --project "$PROJECT" --region "$REGION" --quiet ;;
  *) sed -n '2,13p' "$0"; exit 1 ;;
esac
