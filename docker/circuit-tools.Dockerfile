FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

ARG DEBIAN_FRONTEND=noninteractive
ARG KICAD_NIGHTLY_VERSION=202612261626+1ed62b5336~194~ubuntu26.04.1
ARG KICAD_NIGHTLY_FOOTPRINTS_VERSION=202612230713+a2aff25252~14~ubuntu26.04.1
ARG KICAD_NIGHTLY_SYMBOLS_VERSION=202612250021+376356ea0~12~ubuntu26.04.1
ARG KICAD_NIGHTLY_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/kicad-nightly_202612261626+1ed62b5336~194~ubuntu26.04.1_amd64.deb
ARG KICAD_NIGHTLY_DEB_SHA256=b827050bbb796a8eb3e86557a08f88da6885811b7af3a4c803a184888ba59fbf
ARG KICAD_NIGHTLY_SYMBOLS_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/kicad-nightly-symbols_202612250021+376356ea0~12~ubuntu26.04.1_all.deb
ARG KICAD_NIGHTLY_SYMBOLS_DEB_SHA256=31209a162f0c604f2e9001e66187a8f5a0df050b6ea0ea015c8ffdb078dddd94
ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/kicad-nightly-footprints_202612230713+a2aff25252~14~ubuntu26.04.1_all.deb
ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_SHA256=75e0d415c8fe4be66e9d6c2e9af16dfe847122fd6b8bbf62e501a9dd5c69bc8e
ARG KONNECT_VERSION=0.13.0
ARG KONNECT_SHA256=9c9d28e7d905d8e8519339a78890193f252bc8134993349b40d80e3a67b93512
ARG KONNECT_COMMIT=6bbe3e4f890ba1d37c0e5d5f38ccd03d90958c9e
ARG SEMERU_JRE_VERSION=27.0.1.10
ARG SEMERU_JRE_SHA256=79db24bf0c3f2fd2b3e44190c0ef67f8f74fdc6bae6c84af33be45901d5f5cd8
ARG FREEROUTING_VERSION=2.6.0
ARG FREEROUTING_SHA256=a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729
ARG KICAD_LIBRARY_UTILS_COMMIT=90b0af91eaffcd91552027c3bfd166896f78c7de
ARG CERN_COMMIT=unknown
ARG IMAGE_REVISION=unknown

# Fail the build when the left side of a verification pipe (curl|sha256sum)
# breaks instead of silently passing the right side.
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ENV DEBIAN_FRONTEND=noninteractive
ENV JAVA_HOME=/opt/jre
ENV PATH=/opt/jre/bin:/usr/lib/kicad-nightly/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ENV LD_LIBRARY_PATH=/usr/lib/kicad-nightly/lib/x86_64-linux-gnu

LABEL org.opencontainers.image.source="https://github.com/VibeBB/electrical-circuit-agent" \
      org.opencontainers.image.licenses="BSD-3-Clause" \
      org.opencontainers.image.revision="${IMAGE_REVISION}" \
      circuit.konnect.version="${KONNECT_VERSION}" \
      circuit.konnect.commit="${KONNECT_COMMIT}" \
      circuit.semeru.version="${SEMERU_JRE_VERSION}" \
      circuit.freerouting.version="${FREEROUTING_VERSION}" \
      circuit.klc.commit="${KICAD_LIBRARY_UTILS_COMMIT}" \
      circuit.cern.commit="${CERN_COMMIT}" \
      circuit.kicad.nightly="${KICAD_NIGHTLY_VERSION}"

COPY --from=uv /uv /uvx /usr/local/bin/

# Serve every suite from the master archive: it carries the same -security
# pocket, while security.ubuntu.com can briefly publish an index ahead of its
# pool and 404 packages the index still lists.
RUN grep -q "^URIs: http://security\.ubuntu\.com/ubuntu" \
        /etc/apt/sources.list.d/ubuntu.sources \
    && sed -i "s|^URIs: http://security\.ubuntu\.com/ubuntu/|URIs: http://archive.ubuntu.com/ubuntu/|" \
        /etc/apt/sources.list.d/ubuntu.sources \
    && apt_install_retry() { \
        for attempt in 1 2 3 4 5; do \
            apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
            && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install --no-install-recommends -y "$@" \
            && return 0; \
            [ "$attempt" = 5 ] && return 1; \
            sleep $((attempt * 30)); \
        done; \
    } \
    && apt_install_retry \
        ca-certificates \
        curl \
        git \
        librsvg2-bin \
        poppler-utils \
        python3 \
        software-properties-common \
        xz-utils \
    && for attempt in 1 2 3 4 5; do \
        add-apt-repository --yes ppa:kicad/kicad-dev-nightly && break; \
        [ "$attempt" = 5 ] && exit 1; \
        sleep $((attempt * 30)); \
       done \
    && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
    && download_kicad_deb() { \
        kicad_artifact="${1##*/}"; \
        kicad_pool_url="https://ppa.launchpadcontent.net/kicad/kicad-dev-nightly/ubuntu/pool/main/k/${3}/${kicad_artifact}"; \
        if curl --fail --location --silent --show-error \
            --retry 2 --retry-delay 2 --retry-max-time 60 --retry-all-errors \
            --output "$2" \
            "$kicad_pool_url"; then \
            return 0; \
        fi; \
        curl --fail --location --silent --show-error \
            --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
            --output "$2" \
            "$1"; \
    } \
    && download_kicad_deb \
        "${KICAD_NIGHTLY_DEB_URL}" \
        /tmp/kicad-nightly.deb \
        kicad \
    && echo "${KICAD_NIGHTLY_DEB_SHA256}  /tmp/kicad-nightly.deb" | sha256sum --check \
    && download_kicad_deb \
        "${KICAD_NIGHTLY_SYMBOLS_DEB_URL}" \
        /tmp/kicad-nightly-symbols.deb \
        kicad-library-symbols \
    && echo "${KICAD_NIGHTLY_SYMBOLS_DEB_SHA256}  /tmp/kicad-nightly-symbols.deb" | sha256sum --check \
    && download_kicad_deb \
        "${KICAD_NIGHTLY_FOOTPRINTS_DEB_URL}" \
        /tmp/kicad-nightly-footprints.deb \
        kicad-library-footprints \
    && echo "${KICAD_NIGHTLY_FOOTPRINTS_DEB_SHA256}  /tmp/kicad-nightly-footprints.deb" | sha256sum --check \
    && apt_install_retry \
        /tmp/kicad-nightly.deb \
        /tmp/kicad-nightly-symbols.deb \
        /tmp/kicad-nightly-footprints.deb \
    && apt-mark hold \
        kicad-nightly \
        kicad-nightly-symbols \
        kicad-nightly-footprints \
    && rm -f /tmp/kicad-nightly*.deb \
    # Apply every Ubuntu security fix published after the pinned base
    # digest so the publish Trivy gate cannot trip on fixable findings
    # (apt always pulls the latest published fix).
    && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/circuit/bin /opt/circuit/libraries \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/konnect.tar.gz \
        "https://github.com/mixelpixx/Konnect/releases/download/v${KONNECT_VERSION}/konnect-v${KONNECT_VERSION}-x86_64-unknown-linux-gnu.tar.gz" \
    && echo "${KONNECT_SHA256}  /tmp/konnect.tar.gz" | sha256sum --check \
    && tar -xzf /tmp/konnect.tar.gz -C /tmp \
    && install -m 0755 /tmp/konnect /usr/local/bin/konnect \
    && rm -f /tmp/konnect.tar.gz /tmp/konnect \
    && mkdir -p /usr/share/doc/konnect \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /usr/share/doc/konnect/LICENSE \
        "https://raw.githubusercontent.com/mixelpixx/Konnect/${KONNECT_COMMIT}/LICENSE" \
    && printf '%s\n' \
        "source=https://github.com/mixelpixx/Konnect" \
        "commit=${KONNECT_COMMIT}" \
        "version=v${KONNECT_VERSION}" \
        > /usr/share/doc/konnect/SOURCE

RUN mkdir -p /opt/jre /opt/freerouting \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/semeru-jre.tar.gz \
        "https://github.com/ibmruntimes/semeru27-binaries/releases/download/jdk-${SEMERU_JRE_VERSION}/ibm-semeru-open-jre_x64_linux_${SEMERU_JRE_VERSION}.tar.gz" \
    && echo "${SEMERU_JRE_SHA256}  /tmp/semeru-jre.tar.gz" | sha256sum --check \
    && tar -xzf /tmp/semeru-jre.tar.gz -C /opt/jre --strip-components=1 \
    && rm -f /tmp/semeru-jre.tar.gz \
    && command -v java | grep -E '^/opt/jre/bin/java$' \
    && java -version 2>&1 | grep -F 'Eclipse OpenJ9 VM' >/dev/null \
    && java -version 2>&1 | grep -F "IBM Semeru Runtime Open Edition ${SEMERU_JRE_VERSION}" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /opt/freerouting/freerouting.jar \
        "https://github.com/freerouting/freerouting/releases/download/v${FREEROUTING_VERSION}/freerouting-${FREEROUTING_VERSION}.jar" \
    && echo "${FREEROUTING_SHA256}  /opt/freerouting/freerouting.jar" | sha256sum --check \
    && { java -Djava.awt.headless=true -jar /opt/freerouting/freerouting.jar --version 2>&1 \
        || true; } | grep -F "Freerouting v${FREEROUTING_VERSION}" \
    && mkdir -p /usr/share/doc/freerouting /usr/share/doc/semeru-jre \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /usr/share/doc/freerouting/LICENSE \
        "https://raw.githubusercontent.com/freerouting/freerouting/v${FREEROUTING_VERSION}/LICENSE" \
    && printf '%s\n' \
        "source=https://github.com/freerouting/freerouting" \
        "version=v${FREEROUTING_VERSION}" \
        > /usr/share/doc/freerouting/SOURCE \
    && printf '%s\n' \
        "source=https://github.com/ibmruntimes/semeru27-binaries" \
        "version=jdk-${SEMERU_JRE_VERSION}" \
        > /usr/share/doc/semeru-jre/SOURCE

RUN mkdir -p /opt/kicad-library-utils /usr/share/doc/kicad-library-utils \
    && git -C /opt/kicad-library-utils init \
    && git -C /opt/kicad-library-utils fetch --depth 1 \
        https://gitlab.com/kicad/libraries/kicad-library-utils.git \
        "${KICAD_LIBRARY_UTILS_COMMIT}" \
    && git -C /opt/kicad-library-utils checkout FETCH_HEAD \
    && test "$(git -C /opt/kicad-library-utils rev-parse HEAD)" \
        = "${KICAD_LIBRARY_UTILS_COMMIT}" \
    && cp /opt/kicad-library-utils/COPYING \
        /usr/share/doc/kicad-library-utils/LICENSE \
    && printf '%s\n' \
        "source=https://gitlab.com/kicad/libraries/kicad-library-utils" \
        "commit=${KICAD_LIBRARY_UTILS_COMMIT}" \
        > /usr/share/doc/kicad-library-utils/SOURCE \
    && rm -rf /opt/kicad-library-utils/.git

COPY libraries/cern-kicad-libs /opt/circuit/libraries/cern-kicad-libs
RUN printf '%s\n' "${CERN_COMMIT}" > /opt/circuit/libraries/cern-kicad-libs.commit
COPY scripts/smoke_kicad11_konnect.py /opt/circuit/bin/smoke_kicad11_konnect.py
COPY scripts/konnect_client.py /opt/circuit/bin/konnect_client.py
COPY scripts/e2e_authoring.py /opt/circuit/bin/e2e_authoring.py
COPY pyproject.toml uv.lock /opt/circuit/
COPY src /opt/circuit/src
COPY plugins/circuit /opt/circuit/plugins/circuit

WORKDIR /opt/circuit

RUN if [ -f /usr/share/doc/kicad-nightly-symbols/LICENSE.md ]; then \
        cp /usr/share/doc/kicad-nightly-symbols/LICENSE.md \
          /opt/circuit/libraries/kicad-official-LICENSE.md; \
    else \
        curl --fail --location --silent --show-error \
          --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
          --output /opt/circuit/libraries/kicad-official-LICENSE.md \
          https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master/LICENSE.md; \
    fi \
    && if ! getent group circuit >/dev/null; then groupadd circuit; fi \
    && if getent passwd 1000 >/dev/null; then \
         existing="$(getent passwd 1000 | cut -d: -f1)"; \
         if [ "$existing" != circuit ]; then usermod --login circuit "$existing"; fi; \
         usermod --home /home/circuit --gid circuit circuit; \
       else \
         useradd --uid 1000 --gid circuit --create-home --shell /bin/bash circuit; \
       fi \
    && mkdir -p /home/circuit/.config/kicad /home/circuit/.cache/kicad \
    && chown -R circuit:circuit /home/circuit \
    && uv export --frozen --no-dev --no-emit-project --format requirements-txt \
        --output-file /tmp/circuit-requirements.txt \
    && uv pip install --system --break-system-packages \
        --requirement /tmp/circuit-requirements.txt \
    && uv pip install --system --break-system-packages --no-deps /opt/circuit \
    && kicad-cli --version | grep -E '^[0-9]+\.[0-9]+\.[0-9]+' \
    && kicad-cli api-server --help \
    && pdftoppm -v 2>&1 | grep -i poppler \
    && rsvg-convert --version | grep -i rsvg \
    && konnect --version | grep -F "${KONNECT_VERSION}" \
    && python3 -c "import OCP, circuit, mcp, pydantic; print(circuit.__version__)" \
    && python3 -m circuit.doctor --warn \
    && rm -f /tmp/circuit-requirements.txt \
    && rm -rf /root/.cache/uv \
    && chown -R circuit:circuit /home/circuit


# Refresh apt security fixes after the heavy dependency layers. The publish
# workflow passes a per-run cache buster so this intentionally cheap layer
# cannot reuse a stale cached apt archive state.
ARG SECURITY_UPDATE_CACHE_BUSTER=local
RUN : "${SECURITY_UPDATE_CACHE_BUSTER}" \
    && for attempt in 1 2 3 4 5; do \
        apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
        && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
        && dpkg-query -W -f='${Version}' kicad-nightly | grep -Fx "${KICAD_NIGHTLY_VERSION}" \
        && dpkg-query -W -f='${Version}' kicad-nightly-symbols | grep -Fx "${KICAD_NIGHTLY_SYMBOLS_VERSION}" \
        && dpkg-query -W -f='${Version}' kicad-nightly-footprints | grep -Fx "${KICAD_NIGHTLY_FOOTPRINTS_VERSION}" \
        && rm -rf /var/lib/apt/lists/* \
        && break; \
        [ "$attempt" = 5 ] && exit 1; \
        echo "::warning::apt security-refresh attempt ${attempt} failed; retrying"; \
        sleep $((attempt * 30)); \
    done

# Tighten the login.defs umask to 027 (Lynis AUTH-9328): the image has no
# interactive users, so files created at runtime stay group-readable only.
RUN printf 'UMASK 027\n' >> /etc/login.defs

# CIS Docker DS-0026: the image is a batch CLI, not a long-running service —
# mark the absence of a probe explicitly instead of leaving it undefined.
HEALTHCHECK NONE
