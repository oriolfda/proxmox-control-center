FROM docker:28-cli AS docker-tools
FROM python:3.13-slim

ARG PCC_SOURCE_COMMIT=unknown
ENV PCC_SOURCE_COMMIT=${PCC_SOURCE_COMMIT}
LABEL org.opencontainers.image.revision="${PCC_SOURCE_COMMIT}"

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        openssh-client \
        git \
        curl && \
    rm -rf /var/lib/apt/lists/*

COPY --from=docker-tools /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker-tools /usr/local/libexec/docker/cli-plugins/docker-compose /usr/local/libexec/docker/cli-plugins/docker-compose

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY default_deployer /app/default_deployer
COPY app /app/app
COPY static /app/static

CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8080"]
