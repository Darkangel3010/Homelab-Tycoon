FROM postgres:17-alpine@sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73

# Patch Alpine before the next image refresh. The upstream entrypoint's
# "gosu postgres command" invocation also works with Alpine's su-exec.
RUN apk add --no-cache \
    busybox=1.37.0-r34 busybox-binsh=1.37.0-r34 ssl_client=1.37.0-r34 \
    libcrypto3=3.5.10-r0 libssl3=3.5.10-r0 libxml2=2.13.9-r5 su-exec=0.3-r0 \
    krb5-libs=1.22.4-r0 \
    && unlink /usr/local/bin/gosu
RUN ln -s /sbin/su-exec /usr/local/bin/gosu
