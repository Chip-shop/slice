# Build with: docker build -t veval:clean .
# Linux x86-64; plugins and runtime use the same OSS CAD Suite installation.
# OSS CAD Suite carries glibc 2.35. Build plugins on the same glibc baseline.
FROM ubuntu:22.04 AS build
ARG DEBIAN_FRONTEND=noninteractive
ARG BUILD_JOBS=4
ARG OSS_CAD_RELEASE=2025-06-04
ARG OSS_CAD_BUILD=20250604
ARG SPOT_VERSION=2.15.1

RUN apt-get update && apt-get install -y --no-install-recommends \
    bison build-essential ca-certificates cmake curl flex git libgmp-dev \
    libsqlite3-dev libssl-dev pkg-config python3 xz-utils \
 && rm -rf /var/lib/apt/lists/*
RUN test "$(uname -m)" = x86_64 \
 && curl -fL --retry 3 -o /tmp/oss-cad-suite.tgz \
      "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/${OSS_CAD_RELEASE}/oss-cad-suite-linux-x64-${OSS_CAD_BUILD}.tgz" \
 && tar -xzf /tmp/oss-cad-suite.tgz -C /opt \
 && rm /tmp/oss-cad-suite.tgz
RUN curl -fL --retry 3 -o /tmp/spot.tar.gz \
      "https://www.lrde.epita.fr/dload/spot/spot-${SPOT_VERSION}.tar.gz" \
 && tar -xzf /tmp/spot.tar.gz -C /tmp \
 && cd "/tmp/spot-${SPOT_VERSION}" \
 && ./configure --prefix=/opt/spot --disable-python --disable-static \
 && make -j"${BUILD_JOBS}" \
 && make install \
 && rm -rf /tmp/spot-"${SPOT_VERSION}" /tmp/spot.tar.gz

ENV PATH=/opt/spot/bin:/opt/oss-cad-suite/bin:${PATH}
ENV LD_LIBRARY_PATH=/opt/spot/lib
WORKDIR /opt/veval
COPY CMakeLists.txt Makefile LICENSE README.md ./
COPY src/ src/
COPY tools/ tools/
COPY third_party/ third_party/
COPY test/ test/
RUN make build BUILD_JOBS="${BUILD_JOBS}" \
 && mkdir /opt/veval-bin \
 && for name in veval veval_extract_subtree consflow_jobs consflow_engine consflow_sby \
      consflow_constants consflow_process consflow_check consflow_batch \
      consflow_table consflow_sva_monitor consflow_yosys_identifier \
      consflow_array_observation consflow_live_trace consflow_experiment_store \
      consflow_environment.so consflow_relations.so consflow_observation.so \
      consflow_live2safety.so; do \
      install -m 755 "build/$name" "/opt/veval-bin/$name"; \
    done \
 && { yosys -V; sby --version; ltl2tgba --version; } > /opt/veval-bin/versions.txt

FROM ubuntu:22.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git libgmp10 libsqlite3-0 libssl3 python3 sqlite3 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 veval \
 && mkdir -p /work /opt/veval/experiment \
 && chown veval:veval /work /opt/veval/experiment
COPY --from=build /opt/oss-cad-suite/ /opt/oss-cad-suite/
COPY --from=build /opt/spot/ /opt/spot/
COPY --from=build /opt/veval-bin/ /opt/veval/bin/
COPY LICENSE /opt/veval/LICENSE
COPY src/frontend/hw_cbmc/LICENSE /opt/veval/licences/hw-cbmc
COPY src/util/cbmc/LICENSE /opt/veval/licences/cbmc
COPY src/frontend/hw_cbmc/README.md /opt/veval/licences/source-notices.md
COPY test/workflow/sby.sby /opt/veval/test/workflow/sby.sby
COPY test/tools/sby_unit.sv test/tools/sby_unit_design.v /opt/veval/test/tools/
COPY scripts/containers/smoke_image.sh /opt/veval/smoke.sh
ENV PATH=/opt/veval/bin:/opt/spot/bin:/opt/oss-cad-suite/bin:${PATH}
ENV LD_LIBRARY_PATH=/opt/spot/lib
ENV OSS_CAD_BIN=/opt/oss-cad-suite/bin
ENV CONSFLOW_BUILD_DIR=/opt/veval/bin
WORKDIR /work
USER veval
CMD ["bash"]
