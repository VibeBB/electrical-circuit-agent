# Repackage layer applied to the SDK-built circuit-server image before the
# final digest is attested. Nothing invokes pip at runtime (dependencies are
# uv-installed at image build), but the shipped pip payload vendors
# urllib3/msgpack/setuptools copies the Trivy gate flags. Strip it, plus the
# dead uv cache that would keep scanning stale package copies.
ARG BASE_IMAGE
# npm's vendored tar 7.x line remains ABI/API-compatible with the npm trees
# here; tar 8 removes the callback/Node-stream API npm and pacote use.
ARG TAR_VERSION=7.5.24
# sha256 of https://registry.npmjs.org/tar/-/tar-7.5.24.tgz
ARG TAR_SHA256=c6720e7bb10839d1bc01261741b12ec0e5f46d16f15f5e5691ce6bae561d85f6
ARG HTTP_CACHE_SEMANTICS_VERSION=4.3.0
# sha256 of https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-4.3.0.tgz
ARG HTTP_CACHE_SEMANTICS_SHA256=d75e1e6a11587954da5e2f0e2b5c4b397a16d28cc2f7bdf64e9027fc2fe593ee
FROM ${BASE_IMAGE}
ARG TAR_VERSION
ARG TAR_SHA256
ARG HTTP_CACHE_SEMANTICS_VERSION
ARG HTTP_CACHE_SEMANTICS_SHA256
USER root
RUN rm -rf \
        /agent-server/uv-managed-python/cpython-*/bin/pip* \
        /agent-server/uv-managed-python/cpython-*/lib/python3*/site-packages/pip \
        /agent-server/uv-managed-python/cpython-*/lib/python3*/site-packages/pip-*.dist-info \
        /agent-server/uv-managed-python/cpython-*/lib/python3*/ensurepip \
        /agent-server/.venv/bin/pip* \
        /agent-server/.venv/lib/python3*/site-packages/pip \
        /agent-server/.venv/lib/python3*/site-packages/pip-*.dist-info \
        /root/.cache/uv
RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/node-tar.tgz "https://registry.npmjs.org/tar/-/tar-${TAR_VERSION}.tgz" \
    && echo "${TAR_SHA256}  /tmp/node-tar.tgz" | sha256sum --check \
    && find /agent-server/.venv/lib /acp-node/lib -type d -path '*/npm/node_modules/tar' > /tmp/node-tar.list \
    && test -s /tmp/node-tar.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/node-tar.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${TAR_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/node-tar.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/node-tar.tgz /tmp/node-tar.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/http-cache-semantics.tgz "https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-${HTTP_CACHE_SEMANTICS_VERSION}.tgz" \
    && echo "${HTTP_CACHE_SEMANTICS_SHA256}  /tmp/http-cache-semantics.tgz" | sha256sum --check \
    && find /agent-server/.venv/lib /acp-node/lib -type d -path '*/npm/node_modules/http-cache-semantics' > /tmp/http-cache-semantics.list \
    && test -s /tmp/http-cache-semantics.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/http-cache-semantics.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${HTTP_CACHE_SEMANTICS_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/http-cache-semantics.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/http-cache-semantics.tgz /tmp/http-cache-semantics.list
USER openhands
