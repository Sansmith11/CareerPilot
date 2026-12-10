ARG PYTHON_IMAGE=python:3.12.16-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
RUN groupadd --system --gid 10001 careerpilot \
    && useradd --system --uid 10001 --gid careerpilot --home-dir /app careerpilot \
    && mkdir -p /app/uploads /app/vector_store /app/generated_documents \
    && chown -R careerpilot:careerpilot /app
USER 10001:10001

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
