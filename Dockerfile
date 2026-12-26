# FitSphere AI-Service — CPU-safe image for CI and demos without a GPU.
# For GPU: see docs/15_Deployment_and_DevOps.md (optional nvidia/cuda variant).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AI_DEVICE=cpu \
    AI_MODEL=stub \
    HF_HOME=/models/hf \
    HF_HUB_CACHE=/models/hf/hub

WORKDIR /srv

COPY backend/requirements.txt backend/requirements.txt
COPY backend/pyproject.toml backend/pyproject.toml
RUN pip install --no-cache-dir -e "./backend[cpu]" 2>/dev/null || pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app backend/app

RUN useradd --create-home appuser && chown -R appuser /srv
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "backend"]
