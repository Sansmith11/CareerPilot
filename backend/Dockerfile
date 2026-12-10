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
RUN apt-get update \
    && apt-get install --no-install-recommends -y gosu \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 careerpilot \
    && useradd --system --uid 10001 --gid careerpilot --home-dir /app careerpilot \
    && mkdir -p /app/uploads /app/vector_store /app/generated_documents \
    && chown -R careerpilot:careerpilot /app
COPY entrypoint.sh /usr/local/bin/careerpilot-entrypoint
RUN chmod 0755 /usr/local/bin/careerpilot-entrypoint
ENTRYPOINT ["/usr/local/bin/careerpilot-entrypoint"]

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --proxy-headers --forwarded-allow-ips='*'"]
