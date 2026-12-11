FROM ghcr.io/astral-sh/uv:0.10.9 AS uv
FROM python:3.12-slim

COPY --from=uv /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH" HF_HOME=/models
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev
COPY data/ data/
COPY decisions/ decisions/
COPY eval/ eval/
COPY integrations/ integrations/
COPY service/ service/
EXPOSE 8000
CMD ["uvicorn", "service.api:app", "--host", "0.0.0.0", "--port", "8000"]
