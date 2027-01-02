FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MINDMESH_DB=/data/mindmesh.sqlite3
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY mindmesh ./mindmesh
RUN pip install --no-cache-dir . && \
    mkdir -p /data && \
    chown 10001:10001 /data
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=3).read()" || exit 1
CMD ["python", "-m", "mindmesh", "serve", "--host", "0.0.0.0", "--db", "/data/mindmesh.sqlite3"]
