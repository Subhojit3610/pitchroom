FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app

# Dependencies first, so this layer is cached and only rebuilt when the lock file changes
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY . .
# Run as a normal user; it owns instance/, where the SQLite database is stored
RUN useradd --create-home appuser && mkdir -p instance && chown appuser:appuser instance
USER appuser

EXPOSE 5000
# 2 workers so one slow Gemini call doesn't block every other page
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "run:app"]
