# Mythesis 独立 Docker

本目录内安装独立 Docker Engine 和 Rootless 组件，使用项目自己的 socket、配置、数据目录与客户端目录。系统 Docker 服务和配置没有改动；经用户授权，仅在系统新增了 Rootless 必需的 uidmap 包。

## 常用命令

在服务器执行：

```bash
cd /data/yaominghao/tyf/Mythesis
./docker/status
./docker/start
./docker/docker image ls
./docker/docker system df
./docker/stop
```

`start` 启动后台服务，已经启动时直接返回。SSH 终端关闭后服务可以继续运行。当前没有设置系统开机自动启动，服务器重启后执行 `./docker/start`。

如果希望当前终端里的 `docker` 命令也指向项目实例：

```bash
source /data/yaominghao/tyf/Mythesis/docker/env.sh
command -v docker
docker info --format {{.DockerRootDir}}
```

新终端可以重新 source；实验代码应显式使用本目录的 `docker` 包装命令，不依赖终端环境。包装命令固定了项目的 endpoint，不连接 `/var/run/docker.sock`。

## 目录

- `bin/`：Docker 官方静态程序和 Rootless 组件。
- `client/`：专用客户端配置、Buildx 插件与构建状态。
- `config/`：daemon 配置、安装来源与哈希、Qwen 连接配置。
- `data/`：镜像、容器、构建缓存，由 Docker 管理。
- `run/`：本服务的 socket、PID、运行状态。
- `tmp/`：下载/构建运行期间的临时目录。
- `logs/daemon.log`：独立 Docker 日志。
- 部署验证的镜像、构建缓存、验证目录和日志已按用户要求清理。
- `downloads/`：官方安装包和校验记录。

不应手动删除或编辑 `data/` 内部文件。Task 的 Dockerfile 与依赖清单继续放在 `Task/<任务>/environment/`。镜像按 Task 固定版本，各案例使用新容器；干净、投毒、净化条件共享相同环境版本。

## Qwen 连接

- 主机上的实验调度程序：`http://127.0.0.1:8001/v1`
- 此 Rootless 实例中使用默认 bridge 的容器：`http://10.0.2.2:8001/v1`
- 当前服务模型：`Qwen/Qwen3.5-9B`

这里的 `10.0.2.2` 是本实例 slirp4netns 的主机地址，不是对所有 Docker 都适用的固定地址。为访问仅监听主机回环地址的 Qwen，已显式启用 Rootless 主机回环访问；这也允许本实例中的联网容器尝试连接其他主机回环服务。它没有把 Qwen 额外开放到服务器外网。无需给容器挂载 Docker socket、整个 Mythesis 或模型权重。

## 已知条件

1. 服务器目前使用 cgroup v1。本实例 `CgroupDriver=none`，Docker 的 CPU、内存和进程数 cgroup 限额不能据此认为已经生效。并行负载需保守设置；没有为了部署修改服务器的 cgroup 配置。
2. Docker Hub 直连在验证时超时；公共 ECR Alpine 镜像拉取成功。新 Task 构建前应检查其基础镜像是否能下载，不能把网络失败计为模型任务失败。
3. 项目旧隔离执行后端已移除，旧执行入口明确停用；Docker 实验运行器尚未接入。experiment-runtime.json 只是连接信息。
4. 旧实验记录和生成的 sandbox 已按用户要求清理。原始 Skill、投毒材料、任务验证器和参考解法保持不变。
5. 运行日志有大小限制；`logs/daemon.log` 是服务本身的日志，应在后续日常维护中关注大小。

## 清理后的状态

用户要求关闭部署测试：项目 Docker 服务已停止，测试镜像、容器、卷和构建缓存均已清空。安装程序、Buildx、配置及管理脚本保留。需要时使用 ./docker/start 启动。
