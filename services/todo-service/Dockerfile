FROM python:3.12-alpine AS dependencies

WORKDIR /build
COPY requirements-runtime.txt ./requirements-runtime.txt
RUN pip install --prefix=/install --no-cache-dir --no-compile -r requirements-runtime.txt

FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY --from=dependencies /install /usr/local
ARG APK_UPGRADE_REVISION=local
RUN printf '%s' "$APK_UPGRADE_REVISION" >/dev/null \
    && apk upgrade --no-cache \
    && adduser -D -H appuser

COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser migrations ./migrations
COPY --chown=appuser:appuser alembic.ini wsgi.py ./

USER appuser

EXPOSE 5002

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:5002/health/live', timeout=2)" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--workers", "2", "wsgi:app"]
