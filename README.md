# MiWiFi 流量监控

一个带 HTML 界面的局域网流量统计工具，面向小米 / Redmi 路由器（MiWiFi 固件）。

## 功能

- 自动登录路由器并获取 `stok`，会话失效后自动重新登录
- 定时读取每台设备的累计上传 / 下载字节数与实时速率
- 使用 MySQL 持久化采样数据与流量增量
- 区分普通终端、Mesh 子路由 / AP 节点和未识别设备（`Others`）
- 支持查看单设备的日 / 月流量、实时速率与历史曲线
- 上下载流量比例图：设备汇总环形图、选中设备环形图、各设备 100% 堆叠条形图；可在「累计值 / 采集新增」之间切换口径

## 目录结构

```
.
├── app.py              # Flask Web 服务与 API
├── collector.py        # 后台采样服务
├── miwifi_client.py    # 路由器登录与状态接口封装
├── db.py               # MySQL 建表与数据访问
├── config.py           # 从环境变量读取配置（不含明文密码）
├── templates/
│   └── index.html      # HTML 界面
├── .env.example        # 配置模板
├── requirements.txt
└── .gitignore
```

## 配置

复制 `.env.example` 为 `.env`，填写：

- `ROUTER_HOST`：路由器管理地址，如 `192.168.10.1`
- `ROUTER_ADMIN_PASSWORD`：路由器管理后台密码
- `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE`
- `SAMPLE_INTERVAL`：采样间隔秒数，默认 `30`

`.env` 已被 `.gitignore` 忽略，不会提交到仓库。

## 运行

```bash
pip install -r requirements.txt
python app.py
```

浏览器打开 `http://localhost:5000`。

采集器默认随 Web 服务一起启动；也可以单独运行 `python collector.py`。

## 安全说明

- 路由器管理密码与 MySQL 密码只从环境变量读取，不写入源码或仓库。
- `stok` 只在内存中缓存，不持久化。
- Web 界面默认只监听本机；容器中通过 `WEB_HOST=0.0.0.0` 监听全部网卡。

## 部署到飞牛 NAS

### 方式一：Docker Compose（推荐）

1. 把项目复制到飞牛 NAS 的目录，例如 `/vol1/1000/docker/miwifi-traffic-monitor`。
   Compose 构建只需要这几个文件（`.git`、`fpk/`、`README.md` 都不用传）：

   ```
   .env                  # 已填好密码的配置
   Dockerfile
   docker-compose.yml
   .dockerignore
   requirements.txt
   app.py
   collector.py
   config.py
   db.py
   miwifi_client.py
   templates/index.html
   ```

2. 在该目录复制 `.env.example` 为 `.env`，填写路由器管理密码和 MySQL 密码。
3. 启动：

   ```bash
   cd /vol1/1000/docker/miwifi-traffic-monitor
   docker compose up -d --build
   ```

   飞牛图形界面：「Docker → 项目 → 创建项目」，路径选上述目录，来源选「创建 docker-compose.yml」并粘贴本仓库 `docker-compose.yml` 的内容，勾选「创建项目后立即启动」。

4. 浏览器打开 `http://飞牛NAS IP:5000`。

容器会随 Docker 服务重启自动恢复。修改 `.env` 后到项目页点「重新构建」或执行 `docker compose up -d --build` 即可生效。密码只通过 `env_file: .env` 注入容器，`docker-compose.yml` 里没有任何明文密码。

### 方式二：打包成 .fpk 安装到应用中心

仓库里的 `fpk/` 目录是符合 fnOS 规范的应用模板，已包含：

- `manifest`、`config/privilege`、`config/resource`
- `cmd/` 生命周期脚本与 `main`（start / stop / status）
- `wizard/` 安装向导，可在安装时填写路由器和 MySQL 配置
- `app/docker/docker-compose.yaml`（在设备上构建镜像）
- `app/server/` 完整源码副本
- 包图标与桌面入口图标

打包步骤：

```bash
# 安装 fnpack（1.2.3 或更新版本）后，在 fpk 目录执行
cd fpk
fnpack build
```

生成的 `.fpk` 文件可通过飞牛「应用中心 → 设置 → 手动安装应用」安装。安装向导里填写：

- 路由器管理地址与管理密码
- MySQL 地址、端口、用户名、密码、数据库名
- 采样间隔和 Web 访问端口

如果 `cmd/` 脚本没有执行权限，先在 NAS 上执行：

```bash
chmod +x cmd/*
```

注意：`fpk/app/server` 是源码副本。修改主目录代码后，重新部署或重新打包前需要先同步：

```bash
cp app.py collector.py config.py db.py miwifi_client.py requirements.txt Dockerfile fpk/app/server/
cp templates/index.html fpk/app/server/templates/
```
