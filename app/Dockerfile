# syntax=docker/dockerfile:1
# Base: Docker Hardened Images (dhi.io, login required). The build stage has a
# shell and package tooling; the runtime stage has neither and runs as nonroot.

# === Build stage: resolve dependencies into a virtual environment ===
FROM dhi.io/python:3.13-debian13-dev AS build

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app
# Use the image's own interpreter so the venv resolves in the runtime stage.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=never

# Dependencies first, so this layer caches until the lockfile changes.
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project

COPY . .

# === Runtime stage: no shell, no package manager ===
FROM dhi.io/python:3.13-debian13

WORKDIR /app
COPY --from=build --chown=65532:65532 /app /app

# The image's built-in nonroot user; the Helm chart sets the same UID.
USER 65532
EXPOSE 8000
CMD ["/app/.venv/bin/fastapi", "run", "/app/main.py", "--port", "8000", "--host", "0.0.0.0"]
