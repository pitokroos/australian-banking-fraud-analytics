# Goal 3 (SFIA 9: METL) — Reproducible Containerized Analytics Pipeline
# Runs as a non-root user (appuser) aligned with container security best practices.

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DUCKDB_PATH=/app/data/warehouse.duckdb \
    APP_ROLE=bi_analyst

WORKDIR /app

# Install Python dependencies in a cached layer before copying application code
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy pipeline, SQL engine, and security service
COPY python/ ./python/
COPY sql/ ./sql/

# Prepare writable data directories and drop root privileges
RUN mkdir -p /app/data/raw /app/data/processed \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app

USER appuser

# Deterministically generate Q3 2026 data, build DuckDB Star Schema, and score alerts
CMD ["python", "python/aus_pipeline.py"]
