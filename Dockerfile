FROM ubuntu:24.04

RUN apt-get update && apt-get install -y \
    ca-certificates \
    curl \
    git \
    docker.io \
 && update-ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /mlops-assignment

COPY pyproject.toml .
COPY README.md .
# uv.lock is intentionally not pinned with --locked: adding mlflow means the lock
# is regenerated on first sync. Run `uv lock` locally to pin for full reproducibility.
COPY uv.lock* ./

RUN uv sync

ENV PATH="/mlops-assignment/.venv/bin:$PATH"

COPY scripts scripts/
COPY pipeline pipeline/
COPY dags dags/

# Optional but useful if your script lacks executable bit or shebang issues:
RUN chmod +x scripts/*.sh
