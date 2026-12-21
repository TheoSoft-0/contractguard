# Use Python 3.13 as the application runtime.
FROM python:3.13-slim

# Install the exact uv version used by the developer environment.
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /uvx /bin/

# Configure Python and uv.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONPATH=/app/backend/src \
    PATH=/app/.venv/bin:$PATH

# Establish the project root inside the container.
WORKDIR /app

# Copy dependency configuration first.
COPY pyproject.toml uv.lock README.md ./

# Install locked runtime dependencies.
# Development dependencies and the local project installation are excluded.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Preserve the source directory structure.
COPY backend/src/ ./backend/src/

# Copy the contract definitions and their schemas.
COPY contracts/ ./contracts/

# Copy the agent access policies.
COPY policies/ ./policies/

# Create directories for generated data and runtime reports.
RUN mkdir -p /app/data/generated /app/data/runtime

# Document the service ports.
EXPOSE 8000 8001
