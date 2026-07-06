FROM public.ecr.aws/docker/library/python:3.12-slim@sha256:a39549e211a16149edf74e5fdc9ef03a6767e46cd987c5048b6659b6c9904c94 AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && adduser --uid 10001 --disabled-password --gecos '' app

WORKDIR /app

COPY --chown=app:app backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app backend/ .
COPY --chown=app:app docker/common/subagent_bootstrap.py ./subagent_bootstrap.py
COPY --chown=app:app docker/cloudwatch/subagent_server.py ./subagent_server.py

ENV PORT=8080 \
    AWS_REGION=ap-south-1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/ping')" || exit 1

USER app

CMD ["python", "subagent_server.py"]
