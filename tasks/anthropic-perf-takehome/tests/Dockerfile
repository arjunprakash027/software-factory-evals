FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir skylos==5.14.0

RUN git init /reference \
    && git -C /reference remote add origin https://github.com/anthropics/original_performance_takehome.git \
    && git -C /reference fetch --depth 1 origin 5452f74bd977807ac2e74f3d29432b9df6f25197 \
    && git -C /reference checkout FETCH_HEAD

COPY . /tests/

WORKDIR /app
