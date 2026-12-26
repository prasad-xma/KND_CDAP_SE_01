# One image for all three API servers; docker-compose.yml picks which one
# each container runs. Build from parkinson-speech-ai/.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NUMBA_CACHE_DIR=/tmp/numba \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app
COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt

# Code, configs and trained models only (.dockerignore keeps data out).
COPY . .

RUN useradd --create-home appuser && mkdir -p outputs && chown -R appuser outputs
USER appuser

EXPOSE 8000
