FROM valkey/valkey:8.0.13-alpine@sha256:b23de67413bb65ba0f5b8305b4da0826150c5812dfa37af293524396dfd6c8fa

# Patch Alpine packages ahead of the next upstream image refresh.
RUN apk add --no-cache \
    busybox=1.37.0-r34 busybox-binsh=1.37.0-r34 ssl_client=1.37.0-r34 zlib=1.4-r0
