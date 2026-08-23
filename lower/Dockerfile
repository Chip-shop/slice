# ConsFlow runtime image
# Builds an environment with Python 3.11 + pyslang for running the
# constraint-translation pipeline (main.py) and the test suite.
#
# Note: Synopsys VC Formal is proprietary and is NOT installed here.
# Proof execution (`cd result/<id>/proof/... && make run`) must be done
# on a host that has VC Formal available.

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# System packages: gcc/g++ for any pyslang native bits, make for the
# project Makefile, git for version queries inside the container.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        g++ \
        make \
        git \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Python deps (matches Lib.md + imports across main.py / src / test)
RUN pip install --upgrade pip \
 && pip install \
        pyslang \
        pyyaml \
        pytest

WORKDIR /workspace

# Copy the project in. result/, prompt/, presentation/ and *.log are
# generated artifacts and should not be baked into the image — keep
# them out via .dockerignore.
COPY . /workspace

# Default: drop into a shell. Override with e.g.
#   docker run --rm consflow python3 main.py op83dve
#   docker run --rm consflow make test
CMD ["/bin/bash"]
