# syntax=docker/dockerfile:1.7

FROM ghcr.io/astral-sh/uv:0.9.26 AS uv

FROM python:3.12-slim-bookworm AS builder

COPY --from=uv /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

FROM python:3.12-slim-bookworm AS runtime

# libgomp1: scikit-learn fails at import without it. tesseract-ocr: scanned PDF pages are silently
# left out of the index without it. ca-certificates: outbound TLS. tini: PID 1. curl: HEALTHCHECK.
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
        ca-certificates \
        libgomp1 \
        tesseract-ocr \
        tesseract-ocr-eng \
        tini \
        curl \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home --home-dir /home/app app

# Defaults to production so config.py refuses unsafe settings at boot, not at request time.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/app \
    PATH="/app/.venv/bin:$PATH" \
    PORT=8000 \
    APP_ENV=production

WORKDIR /app

# Same absolute path as the build stage: venv console scripts have absolute shebangs.
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app . /app

RUN mkdir -p /app/var/storage && chown -R app:app /app/var

USER app

EXPOSE 8000

# /livez checks no database or provider, so a Neon hiccup cannot restart every replica at once.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/livez" || exit 1

# tini is PID 1 so SIGTERM reaches uvicorn or arq; a bare server as PID 1 ignores it and is SIGKILLed.
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/app/scripts/start.sh"]
