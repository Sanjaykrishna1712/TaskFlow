FROM golang:1.26.11-trixie AS gosu-builder

# Build the PostgreSQL privilege-dropping helper with a patched Go standard library.
ENV CGO_ENABLED=0 \
    GOFLAGS=-trimpath
RUN git clone --depth 1 --branch 1.20 https://github.com/tianon/gosu.git /src/gosu \
    && cd /src/gosu \
    && go build -o /go/bin/gosu .

FROM postgres:18

ARG APT_UPGRADE_REVISION=local

# Refresh Debian security updates during each CI run without invalidating the
# unrelated gosu build layer.
RUN printf '%s' "$APT_UPGRADE_REVISION" >/dev/null \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# The base image's gosu was compiled with a vulnerable Go toolchain.
COPY --from=gosu-builder --chmod=0755 /go/bin/gosu /usr/local/bin/gosu

# The official image runs this initialization script only for a new data directory.
COPY init/01-taskflow-roles-and-databases.sql /docker-entrypoint-initdb.d/01-taskflow-roles-and-databases.sql
