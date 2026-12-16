# syntax=docker/dockerfile:1.7
# ---------------------------------------------------------------------------
# Stage 1a: Tailwind CSS (standalone CLI, no Node.js). Scans templates/ only.
# ---------------------------------------------------------------------------
FROM debian:bookworm-slim AS css
ARG TAILWIND_VERSION=v4.3.5
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN case "${TARGETARCH:-amd64}" in arm64) arch=arm64 ;; *) arch=x64 ;; esac \
    && curl -fsSL -o /usr/local/bin/tailwindcss \
       "https://github.com/tailwindlabs/tailwindcss/releases/download/${TAILWIND_VERSION}/tailwindcss-linux-${arch}" \
    && chmod +x /usr/local/bin/tailwindcss
WORKDIR /src
COPY tailwind/ tailwind/
COPY templates/ templates/
RUN tailwindcss -i tailwind/input.css -o /out/site.css --minify

# ---------------------------------------------------------------------------
# Stage 1b: Python wheels (build tools stay in this stage)
# ---------------------------------------------------------------------------
FROM python:3.13-slim AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev \
        libjpeg62-turbo-dev zlib1g-dev libwebp-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---------------------------------------------------------------------------
# Stage 2: runtime
# ---------------------------------------------------------------------------
FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    PORT=8000

# gettext: compilemessages. libpq5: psycopg. libjpeg/zlib/libwebp: Pillow runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
        gettext libpq5 libjpeg62-turbo zlib1g libwebp7 libwebpmux3 libwebpdemux2 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --home-dir /app --shell /usr/sbin/nologin app

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels /wheels/* && rm -rf /wheels

WORKDIR /app
COPY --chown=app:app . .
COPY --from=css --chown=app:app /out/site.css core/static/css/site.css

# Build-time only: a throwaway SECRET_KEY and a dummy DB URL (no DB is contacted).
RUN SECRET_KEY=build-only-not-secret \
    DATABASE_URL=sqlite:////tmp/build.sqlite3 \
    USE_R2=False \
    python manage.py compilemessages --ignore="venv/*" \
    && SECRET_KEY=build-only-not-secret DATABASE_URL=sqlite:////tmp/build.sqlite3 USE_R2=False \
    python manage.py collectstatic --noinput \
    && rm -f /tmp/build.sqlite3 \
    && mkdir -p /app/media \
    && chown -R app:app /app

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz/', timeout=4).status == 200 else 1)"

CMD ["gunicorn", "--config", "gunicorn.conf.py", "config.wsgi:application"]
