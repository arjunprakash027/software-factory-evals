FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    curl \
    git \
    tar \
    && rm -rf /var/lib/apt/lists/*

# Install Linux herdr-core (hc) natively inside the container.
RUN curl -fsSL https://releases.herdr.dev/core/install.sh | HC_INSTALL_DIR=/usr/local/bin sh \
    && hc --version

# Install skylos for optional anti-shortcut auditing in the verifier.
RUN pip install --no-cache-dir skylos || echo "skylos install skipped"

WORKDIR /app

# Clone exact pinned commit and reset git history to one clean local commit so no upstream remote leaks.
RUN git init -b main \
    && git remote add origin https://github.com/anthropics/original_performance_takehome.git \
    && git fetch --depth 1 origin 5452f74bd977807ac2e74f3d29432b9df6f25197 \
    && git checkout FETCH_HEAD \
    && rm -rf .git \
    && git init -b main \
    && git config user.email "eval@example.com" \
    && git config user.name "Eval" \
    && git add -A \
    && git commit -m "initial"
