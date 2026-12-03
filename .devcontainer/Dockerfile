# Development container for the Protos-native website. Bash and standard
# utilities prepare assets; Python is only for tests. The Native runtime is supplied by the
# maintainer (bind-mounted or installed with the official installer) and is
# selected with PROTOS=...
FROM docker.io/library/debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash-completion ca-certificates curl git make python3 unzip jq openssl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 --shell /bin/bash dev \
    && mkdir -p /workspaces/protos-website \
    && chown -R dev:dev /workspaces/protos-website

WORKDIR /workspaces/protos-website
USER dev
