# Batch ETL job image. Runs the pipeline once and exits (no server,
# so no HEALTHCHECK). Defaults run the bundled sample data into /tmp.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so this layer is cached between code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY etl_pipeline/ ./etl_pipeline/
COPY data/ ./data/

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["python", "-m", "etl_pipeline"]
CMD ["--input", "data/sample_orders.csv", "--db", "/tmp/orders.db", "--quarantine", "/tmp/quarantine.csv"]
