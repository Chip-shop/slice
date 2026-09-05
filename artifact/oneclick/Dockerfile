# Build from the repository root:
#   docker build -t consflow-artifact -f artifact/oneclick/Dockerfile .
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
ARG SLANG_TAG=v7.0
ARG SPOT_VERSION=2.11.6
ARG CVC5_VERSION=1.2.0
ARG OSS_CAD_RELEASE=2025-06-04
ARG OSS_CAD_BUILD=20250604
ARG BUILD_JOBS=8

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash bison build-essential ca-certificates cmake curl file flex g++ git \
    libbdd-dev libgmp-dev libxml2-dev make pkg-config python3 python3-dev python3-matplotlib \
    tar unzip util-linux wget xz-utils zlib1g-dev \
 && rm -rf /var/lib/apt/lists/*

# The three non-system tool versions are explicit image build arguments.  They
# are source builds where practical; cvc5 and OSS CAD Suite use their official
# versioned release archives because the artifact invokes their executables.
WORKDIR /opt/src
RUN git clone --depth 1 --branch ${SLANG_TAG} https://github.com/MikePopoloski/slang.git \
 && cmake -S slang -B slang/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/slang \
 && cmake --build slang/build -j"${BUILD_JOBS}" \
 && cmake --install slang/build
RUN curl -fsSLO "https://www.lrde.epita.fr/dload/spot/spot-${SPOT_VERSION}.tar.gz" \
 && tar -xzf "spot-${SPOT_VERSION}.tar.gz" \
 && cd "spot-${SPOT_VERSION}" \
 && ./configure --prefix=/opt/spot --disable-python \
 && make -j"${BUILD_JOBS}" \
 && make install
RUN curl -fsSLo cvc5.zip "https://github.com/cvc5/cvc5/releases/download/cvc5-${CVC5_VERSION}/cvc5-Linux-x86_64-static.zip" \
 && unzip -q cvc5.zip \
 && mv cvc5-Linux-x86_64-static /opt/cvc5 \
 && rm cvc5.zip
RUN curl -fsSLo oss-cad-suite.tgz "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/${OSS_CAD_RELEASE}/oss-cad-suite-linux-x64-${OSS_CAD_BUILD}.tgz" \
 && tar -xzf oss-cad-suite.tgz -C /opt \
 && rm oss-cad-suite.tgz

ENV PATH=/opt/slang/bin:/opt/spot/bin:/opt/cvc5/bin:/opt/oss-cad-suite/bin:${PATH}
ENV LD_LIBRARY_PATH=/opt/spot/lib
ENV CONSFLOW_FROZEN_ROOT=/artifact/frozen

WORKDIR /work/veval
COPY CMakeLists.txt Makefile README.md Agent.md LICENSE /work/veval/
COPY artifact /work/veval/artifact
COPY benchmark /work/veval/benchmark
COPY docs /work/veval/docs
COPY scripts /work/veval/scripts
COPY src /work/veval/src
COPY test /work/veval/test
COPY third_party /work/veval/third_party
COPY frozen /artifact/frozen

# Build the vendored engine by its own supported make path, then the wrapper.
RUN make -C third_party/hw-cbmc/lib/cbmc/src minisat2-download \
 && make -C third_party/hw-cbmc/src -j"${BUILD_JOBS}" \
      CXXFLAGS="-fno-PIE" LINKFLAGS="-no-pie" \
 && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_CXX_FLAGS="-fno-PIE" -DCMAKE_EXE_LINKER_FLAGS="-no-pie" \
 && cmake --build build -j"${BUILD_JOBS}"

# Round 0 sees a separately rooted immutable ledger. Its golden derived
# CSV/SVG artifacts are created while the image is built, then compared at
# runtime without launching veval.
RUN python3 artifact/oneclick/round0.py \
      --root /work/veval --frozen /artifact/frozen \
      --out /artifact/round0-build --golden-dir /artifact/frozen/round0-derived \
      --write-golden \
 && chmod -R a-w /artifact/frozen \
 && mkdir -p artifact/runs log/runs Result/runs

RUN usermod --login artifact --home /home/artifact --move-home ubuntu \
 && groupmod --new-name artifact ubuntu \
 && usermod --groups artifact artifact \
 && chown -R artifact:artifact artifact/runs log/runs Result/runs benchmark build \
 && chmod +x artifact/oneclick/run_experiment.sh artifact/oneclick/container_entrypoint.sh
USER artifact
ENTRYPOINT ["/work/veval/artifact/oneclick/container_entrypoint.sh"]
CMD ["bash"]
