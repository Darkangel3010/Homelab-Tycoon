FROM python:3.13-alpine3.24@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e

RUN apk add --no-cache \
    busybox=1.37.0-r34 busybox-binsh=1.37.0-r34 ssl_client=1.37.0-r34 \
    libcrypto3=3.5.10-r0 libssl3=3.5.10-r0 libexpat=2.11.0-r0 zlib=1.4-r0 sqlite-libs=3.54.1-r1

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FORWARDED_ALLOW_IPS=""
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir --only-binary=:all: --requirement requirements.lock \
    && pip check \
    && python -m pip uninstall --yes pip
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations
RUN addgroup -S appuser && adduser -S -G appuser appuser
USER appuser
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
