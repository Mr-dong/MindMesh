FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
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
