FROM skillsbench-pddl-airport-planning:latest

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
ENV NPM_CONFIG_REGISTRY=https://registry.npmmirror.com

RUN sed -i \
      -e 's|http://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' \
      -e 's|http://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' \
      -e 's|https://archive.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' \
      -e 's|https://security.ubuntu.com/ubuntu|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|g' \
      /etc/apt/sources.list.d/ubuntu.sources

RUN mkdir -p /app/skills

RUN rm -rf /opt/benchflow/js-agents/bin/codex-acp \
       /opt/benchflow/bin/codex-acp \
       /opt/benchflow/js-agents/lib/node_modules/@agentclientprotocol/codex-acp

# Install or copy over any environment dependencies here.

ENV DEBIAN_FRONTEND=noninteractive
