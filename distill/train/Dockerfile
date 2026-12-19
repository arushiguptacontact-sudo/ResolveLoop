# GPU training image for the small triage model (ADR 0006). Built remotely by Cloud Build;
# runs as a Cloud Run job on one NVIDIA L4 with the GCS bucket mounted at /data and /out.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-devel
ENV PIP_NO_CACHE_DIR=1 HF_HUB_ENABLE_HF_TRANSFER=1 HF_HOME=/tmp/hf
RUN pip install --upgrade pip && pip install unsloth trl datasets pyyaml hf_transfer
WORKDIR /app
COPY distill/train/train.py distill/train/entrypoint.sh ./
COPY data/cfpb/product_map.yaml ./
ENTRYPOINT ["bash", "entrypoint.sh"]
