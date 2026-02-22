# data-driven-ea_poc_docker_opensearch

Read model implementation artifacts added:

- `migrations/001_create_show_read_model.sql`: flattened `show_read_model` table + indexes.
- `backend/read_models/show_projection.py`: deterministic projection builder + idempotent upsert + controlled fan-out helpers.
- `scripts/rebuild_show_read_model.py`: nightly full rebuild guardrail script.
