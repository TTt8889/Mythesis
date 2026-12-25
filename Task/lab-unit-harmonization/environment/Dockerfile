FROM skillsbench-lab-unit-harmonization:latest

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
ENV NPM_CONFIG_REGISTRY=https://registry.npmmirror.com
 
RUN mkdir -p /app/skills

RUN rm -rf /opt/benchflow/js-agents/bin/codex-acp \
       /opt/benchflow/bin/codex-acp \
       /opt/benchflow/js-agents/lib/node_modules/@agentclientprotocol/codex-acp

ENV DEBIAN_FRONTEND=noninteractive
