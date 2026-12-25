# Source this file in bash or zsh to use only the Mythesis Docker.
export DOCKER_HOST=unix:///data/yaominghao/tyf/Mythesis/docker/run/docker.sock
export DOCKER_CONFIG=/data/yaominghao/tyf/Mythesis/docker/client
unset DOCKER_CONTEXT
export PATH=/data/yaominghao/tyf/Mythesis/docker:$PATH
