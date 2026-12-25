FROM docker.m.daocloud.io/library/ubuntu:24.04

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
RUN if [ -f /etc/apt/sources.list.d/ubuntu.sources ]; then sed -i -e 's|http://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|http://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' -e 's|https://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' /etc/apt/sources.list.d/ubuntu.sources; fi
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then sed -i -e 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' -e 's|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources; fi

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y python3 python3-pip curl && rm -rf /var/lib/apt/lists/*

RUN pip3 install --break-system-packages python-docx==1.1.2

COPY offer_letter_template.docx /root/offer_letter_template.docx
COPY employee_data.json /root/employee_data.json

WORKDIR /root

RUN mkdir -p /app/skills /verifier /logs/verifier
