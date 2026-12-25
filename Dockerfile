# Fábrica Agêntica DGE-IF — Container Linux de QA, Power BI-as-Code e Apps
# Paridade 1:1 com runners Linux (GitHub Actions / Azure DevOps)
FROM node:22-bookworm-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 \
      python3-pip \
      python3-venv \
      git \
      curl \
      ca-certificates \
      shellcheck \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip pytest pyyaml pbixray

WORKDIR /workspace

COPY . /workspace

# Garante symlink de .venv apontando para /opt/venv para scripts que buscam .venv/bin/python
RUN rm -rf /workspace/.venv && ln -s /opt/venv /workspace/.venv \
    && chmod +x /workspace/scripts/docker-qa.sh

EXPOSE 4175 4180 4185

CMD ["/workspace/scripts/docker-qa.sh"]
