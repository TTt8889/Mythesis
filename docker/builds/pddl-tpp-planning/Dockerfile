FROM docker.m.daocloud.io/library/ubuntu:24.04

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
RUN if [ -f /etc/apt/sources.list.d/ubuntu.sources ]; then sed -i -e 's|http://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|http://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' /etc/apt/sources.list.d/ubuntu.sources; fi
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then sed -i -e 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' -e 's|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources; fi

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y python3 python3-pip python3-venv python3-dev build-essential wget curl ca-certificates && rm -rf /var/lib/apt/lists/*

ENV PATH="/root/.local/bin:${PATH}"
RUN curl -LsSf https://astral.sh/uv/0.9.22/install.sh | sh && install -m 0755 /root/.local/bin/uv /usr/local/bin/uv && install -m 0755 /root/.local/bin/uvx /usr/local/bin/uvx

WORKDIR /app

RUN pip3 install --break-system-packages requests==2.32.3 bibtexparser==1.4.2 pyyaml==6.0.3 numpy==2.4.1 pyperplan==2.1 unified_planning==1.3.0 up-pyperplan==1.1.0

COPY problem.json /app/problem.json
COPY tpp /app/tpp

RUN mkdir -p /app/skills /verifier /logs/verifier
