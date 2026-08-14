FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install uv (fast, lockfile-driven dependency management).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install production dependencies first (better layer caching).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy the application source.
COPY . .

# Install the project package itself.
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Run as a non-root user. Logs/static are written under /app at runtime.
RUN useradd --create-home --uid 1000 appuser && chown -R appuser:appuser /app
USER appuser

ENV PATH="/app/.venv/bin:$PATH" \
    UV_NO_SYNC=1

EXPOSE 8000

# Everything runs through uv (uv run is a no-op here since deps are already
# installed — it just guarantees the right interpreter + PATH).
CMD ["sh", "-c", "uv run python manage.py migrate --noinput && uv run gunicorn blog_backend.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile -"]
