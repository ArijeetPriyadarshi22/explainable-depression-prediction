FROM python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app HOME=/tmp LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
WORKDIR /app
COPY deploy/containers/common.txt deploy/containers/constraints.txt /tmp/dependencies/
RUN python -m pip install --no-cache-dir -c /tmp/dependencies/constraints.txt -r /tmp/dependencies/common.txt \
    && python -m pip check
COPY service /app/service

FROM base AS api
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "service.api:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]

FROM base AS worker
ENV OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 XDG_CACHE_HOME=/tmp/.cache XAI_CACHE_ONLY=1
COPY deploy/containers/worker.txt /tmp/dependencies/
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        --extra-index-url https://pypi.org/simple -c /tmp/dependencies/constraints.txt torch==2.15.0+cpu \
    && python -m pip install --no-cache-dir -c /tmp/dependencies/constraints.txt -r /tmp/dependencies/worker.txt \
    && python -m pip check
COPY architecture /app/architecture
COPY shared /app/shared
COPY benchmarks/mcp_service_fixture.py /app/benchmarks/mcp_service_fixture.py
USER 10001:10001
CMD ["python", "-m", "service.worker"]
