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
      openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir \
      pytest==9.1.1 \
      pyyaml==6.0.3 \
      pbixray==0.15.6 \
      ruff==0.17.8 \
      pyspark==4.0.5

RUN GITLEAKS_VERSION=8.30.1 \
    && ARCH="$(dpkg --print-architecture)" \
    && case "$ARCH" in amd64) GARCH=x64 ;; arm64) GARCH=arm64 ;; *) echo "Unsupported arch: $ARCH" >&2; exit 1 ;; esac \
    && curl -fsSL "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_${GARCH}.tar.gz" -o /tmp/gitleaks.tgz \
    && tar -xzf /tmp/gitleaks.tgz -C /usr/local/bin gitleaks \
    && rm -f /tmp/gitleaks.tgz \
    && gitleaks version

WORKDIR /workspace

COPY . /workspace

# Garante symlink de .venv apontando para /opt/venv para scripts que buscam .venv/bin/python
RUN rm -rf /workspace/.venv && ln -s /opt/venv /workspace/.venv \
    && chmod +x /workspace/scripts/docker-qa.sh

EXPOSE 4175 4180 4185

CMD ["/workspace/scripts/docker-qa.sh"]
