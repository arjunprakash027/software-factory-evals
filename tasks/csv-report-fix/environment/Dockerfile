FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    curl \
    git \
    tar \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5

# Install Linux herdr-core (hc) natively inside the container.
RUN curl -fsSL https://releases.herdr.dev/core/install.sh | HC_INSTALL_DIR=/usr/local/bin sh \
    && hc --version

# Bridge Harbor's ~/.agy/antigravity-cli/skills copy target to agy's actual skill dirs.
RUN mkdir -p /root/.agy/antigravity-cli/skills /root/.gemini/antigravity-cli /root/.agents \
    && ln -s /root/.agy/antigravity-cli/skills /root/.gemini/antigravity-cli/skills \
    && ln -s /root/.agy/antigravity-cli/skills /root/.agents/skills

ENV PYTHONPATH=/app/src

WORKDIR /app
COPY app/ /app/

RUN git init -b main \
    && git config user.email "eval@example.com" \
    && git config user.name "Eval" \
    && git add -A \
    && git commit -m "initial"
