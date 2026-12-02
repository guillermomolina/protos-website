# Protos-native website image contract (linux/amd64 only).
#
# Inputs that MUST be supplied explicitly; there are no defaults, so a missing
# production identity prevents the build instead of selecting a mutable
# dependency:
#   BASE_IMAGE           glibc runtime base pinned by digest (name@sha256:...);
#                        must provide /bin/sh, /bin/bash and useradd
#   UNPACK_IMAGE         digest-pinned image with sha256sum and python3, used
#                        only in the verification stage (not shipped)
#   NATIVE_DIST_SHA256   SHA-256 of the verified Protos Native distribution
#   NATIVE_DIST_VERSION  Protos Native version contained in the archive
# Build context requirements (prepared before the build):
#   dist-input/protos-native.zip   the verified Native distribution archive
#   .prepared/data/                make prepare-assets BIND_ADDR=0.0.0.0 PORT=8080
#                                  (container-private backend; never published
#                                  directly: Traefik is the only ingress)
#
# Selecting the production artifact identity belongs to WEB016-E.

ARG BASE_IMAGE
ARG UNPACK_IMAGE

FROM --platform=linux/amd64 ${UNPACK_IMAGE} AS unpack
ARG BASE_IMAGE
ARG UNPACK_IMAGE
ARG NATIVE_DIST_SHA256
ARG NATIVE_DIST_VERSION
SHELL ["/bin/sh", "-eu", "-c"]
RUN for image in "${BASE_IMAGE}" "${UNPACK_IMAGE}"; do case "$image" in *@sha256:????????????????????????????????????????????????????????????????) ;; \
      *) echo "images must be pinned by sha256 digest" >&2; exit 1 ;; esac; done; \
    case "${BASE_IMAGE}" in *@sha256:????????????????????????????????????????????????????????????????) ;; \
      *) echo "BASE_IMAGE must be pinned by sha256 digest" >&2; exit 1 ;; esac; \
    case "${NATIVE_DIST_SHA256}" in ????????????????????????????????????????????????????????????????) ;; \
      *) echo "NATIVE_DIST_SHA256 is required" >&2; exit 1 ;; esac; \
    test -n "${NATIVE_DIST_VERSION}" || { echo "NATIVE_DIST_VERSION is required" >&2; exit 1; }; \
    case "${NATIVE_DIST_VERSION}" in *SNAPSHOT*) echo "A development SNAPSHOT is not a release" >&2; exit 1 ;; esac

COPY dist-input/protos-native.zip /tmp/protos-native.zip
RUN echo "${NATIVE_DIST_SHA256}  /tmp/protos-native.zip" | sha256sum -c - \
    && mkdir -p /opt/protos \
    && python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" /tmp/protos-native.zip /opt/protos \
    && launcher="$(find /opt/protos -path '*/bin/protos' -type f | head -n 1)" \
    && test -n "$launcher" && chmod 0755 "$launcher" \
    && ln -s "$launcher" /opt/protos/protos

FROM --platform=linux/amd64 ${BASE_IMAGE} AS production
ARG NATIVE_DIST_SHA256
ARG NATIVE_DIST_VERSION
COPY --from=unpack /opt/protos /opt/protos
RUN ln -s /opt/protos/protos /usr/local/bin/protos \
    && useradd --system --uid 10001 --home-dir /nonexistent --shell /usr/sbin/nologin protos-website

WORKDIR /app
COPY --chown=root:root package.toml protos.lock protos-runtime.lock.json ./
COPY --chown=root:root Main ./Main
COPY --chown=root:root Handler ./Handler
COPY --chown=root:root Site ./Site
# Package exports declared in package.toml must resolve; the test entries are
# never started by the image and receive no grants.
COPY --chown=root:root WebsiteTests ./WebsiteTests
COPY --chown=root:root TransportTests ./TransportTests
COPY --chown=root:root tests/native ./tests/native
COPY --chown=root:root .prepared/data /data
RUN chmod -R a-w /app /data

LABEL org.opencontainers.image.title="Protos Website" \
      org.opencontainers.image.description="Protos-native website service" \
      io.protoslang.native.version="${NATIVE_DIST_VERSION}" \
      io.protoslang.native.sha256="${NATIVE_DIST_SHA256}"

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["/bin/bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/8080 && printf 'GET /healthz HTTP/1.1\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n' >&3 && head -n 1 <&3 | grep -q ' 200 '"]

CMD ["protos", "run", "--allow-network", "--allow-resolver", "--allow-timing", "--allow-clock", "--allow-filesystem=/data", "--service=service", "Main"]
