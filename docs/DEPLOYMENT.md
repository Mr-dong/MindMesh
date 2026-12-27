# Deploy MindMesh locally · 本地部署

Requires Docker Engine with the Compose plugin. From a fresh clone, run `docker compose up -d --build`. The first build downloads a Python base image. The service listens on `127.0.0.1:8765`; the database lives in the named volume `mindmesh-data`.

```bash
curl -s http://127.0.0.1:8765/health
curl -s http://127.0.0.1:8765/v1/memories \
  -H 'Content-Type: application/json' \
  -d '{"namespace":"demo","agent_id":"personal","key":"briefing.style","type":"preference","text":"Three bullets","source":"user","expected_version":0}'
curl -s http://127.0.0.1:8765/v1/context \
  -H 'Content-Type: application/json' \
  -d '{"namespace":"demo","agent_id":"personal","keys":["briefing.style"]}'
```

The create-only example expects an empty demo profile. Repeating it returns HTTP 409. Read the current version before changing an existing value. [Full API](DESIGN.md).

## Operations · 运维

- `docker compose logs -f mindmesh` shows service logs.
- `docker compose restart mindmesh` restarts the service without deleting data.
- After pulling changes, back up the database, then run `docker compose up -d --build`.
- `docker compose down` stops the service and retains the volume. `docker compose down -v` permanently deletes the volume.
- If port 8765 is occupied, edit the host side of the port mapping in `compose.yaml`, then recreate the service.

For a consistent online SQLite backup, create a new file inside the container and copy it to the host. The backup includes memory history and suggestions. Treat it as sensitive data. These commands assume the temporary backup path is unused:

```bash
docker compose exec mindmesh python -m mindmesh backup --db /data/mindmesh.sqlite3 --output /tmp/mindmesh-backup.sqlite3
docker compose cp mindmesh:/tmp/mindmesh-backup.sqlite3 ./mindmesh-backup.sqlite3
docker compose exec mindmesh rm /tmp/mindmesh-backup.sqlite3
```

To restore the backup above, first save any newer data you want to keep. The following commands stop the service, check the backup, then replace the database in the volume. They restore the whole database, including pending suggestions and revisions.

```bash
docker compose stop mindmesh
docker compose run --rm --no-deps -v "$(pwd):/restore:ro" --entrypoint python mindmesh -c 'import sqlite3, shutil; p="/restore/mindmesh-backup.sqlite3"; c=sqlite3.connect("file:"+p+"?mode=ro", uri=True); assert c.execute("PRAGMA quick_check").fetchone()[0] == "ok"; c.close(); shutil.copyfile(p, "/data/mindmesh.sqlite3")'
docker compose up -d
```

Practice restoration on a separate copy first. `python -m mindmesh backup --db SOURCE --output NEW_FILE` also works without Docker and refuses to overwrite an existing file.

## Scope · 使用范围

This is a single-machine early foundation. The HTTP API has no authentication or TLS, and scopes are selectors rather than access controls. Keep its port on loopback, share it only with trusted local processes, and do not deploy it to the public internet. SQLite and backups are plaintext. Docker persists data through restarts but does not provide automatic backups. MCP runs as a separate process and needs access to the same database path if sharing memory with HTTP. The default Docker volume is not automatically mounted into a host MCP process. For a host assistant, use the [MCP setup guide](INTEGRATIONS.md) and a separate database, or configure an explicitly shared path with appropriate permissions.

No model, vector database or API key is required for the default local service. Retrieval uses lexical matching unless a local Ollama embedding model is configured. See the [semantic retrieval guide](SEMANTIC-RETRIEVAL.md) for setup and privacy boundaries. Natural-language extraction and user approval remain the host agent's responsibility. Stronger access controls and broader host integration testing remain future work.
