FROM docker.m.daocloud.io/library/python:3.12-slim

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
RUN if [ -f /etc/apt/sources.list.d/ubuntu.sources ]; then sed -i -e 's|http://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|http://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' /etc/apt/sources.list.d/ubuntu.sources; fi
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then sed -i -e 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' -e 's|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources; fi

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y curl git build-essential && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir numpy==1.26.4 pandas==2.2.2 scipy==1.13.1 matplotlib==3.9.0 pytest pytest-json-ctrf

WORKDIR /root

COPY data /root/environment/data

RUN mkdir -p /app/skills /verifier /logs/verifier
