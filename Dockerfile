# Public demo image: hybrid web UI (live model when available, recorded runs otherwise).
FROM python:3.14-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY docs/bench_runs ./docs/bench_runs
RUN uv sync --frozen --no-dev
ENV MANDATE_PUBLIC=1 MANDATE_BIND=0.0.0.0 PORT=8000
EXPOSE 8000
CMD [".venv/bin/python", "-m", "mandate.web"]
