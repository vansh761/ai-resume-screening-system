# --- Stage 1: build dependencies ---
FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch FIRST, from PyTorch's own CPU wheel index.
# Why: sentence-transformers depends on torch>=1.11.0 with no upper
# bound, and pip's default resolver on Linux picks the CUDA-enabled
# build (500MB+ torch, plus gigabytes of NVIDIA CUDA libraries) even
# though this container has no GPU and never will. Installing the
# small CPU-only wheel here means when sentence-transformers is
# installed next, pip sees torch's version constraint is already
# satisfied and never attempts the CUDA download at all.
#
# Layer order matters: this step is BEFORE `COPY requirements.txt`, so
# editing requirements.txt does not invalidate it and torch is not
# downloaded again. Keep the version in sync with TORCH_VERSION in
# .github/workflows/ci.yml.
RUN pip install --no-cache-dir --user --default-timeout=1000 \
    torch==2.3.1+cpu --index-url https://download.pytorch.org/whl/cpu

# Exact versions of every package (constraints.txt): an unpinned transitive
# dependency (kombu) once resolved to a release that needed a newer redis-py than
# requirements.txt allowed, and the Celery broker stopped working. CI uses the same file.
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir --user --default-timeout=1000 -c constraints.txt -r requirements.txt

# --- Stage 2: runtime image ---
FROM python:3.11-slim AS runtime

WORKDIR /app

# /app is chowned (non-recursively) so the app can create its uploads
# directory when the image runs without a bind mount.
RUN groupadd -r appuser && useradd -r -g appuser -m appuser \
    && chown appuser:appuser /app

COPY --from=builder --chown=appuser:appuser /root/.local /home/appuser/.local
USER appuser

ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Bake the embedding model into the image, BEFORE the application code is
# copied: code changes then never re-download it, and the image works
# offline (tests and CI check this with HF_HUB_OFFLINE=1).
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Application code last: it changes most often. --chown avoids the second
# copy of every file that a separate `chown -R` layer would create.
COPY --chown=appuser:appuser . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
