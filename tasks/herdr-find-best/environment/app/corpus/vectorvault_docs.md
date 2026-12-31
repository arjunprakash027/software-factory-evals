# VectorVault Official Docs (2026-11)

- License: Apache-2.0
- Maintenance: v3.1 released November 2026 (active).
- Architecture: Requires a persistent background Docker Compose stack (`vectorvault-server` + `redis` sidecar).
- Memory footprint: Minimum 12 GB RAM recommended for 500k JSONL documents; 16 GB preferred.
- Offline mode: Supports local deployment once container images are pulled.
- Query latency: 15 ms average after cluster warm-up.
