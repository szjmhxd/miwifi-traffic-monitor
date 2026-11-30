# MiWiFi 流量监控

一个带 HTML 界面的局域网流量统计工具，面向小米 / Redmi 路由器（MiWiFi 固件）。

## 功能

- 自动登录路由器并获取 `stok`，会话失效后自动重新登录
- 定时读取每台设备的累计上传 / 下载字节数与实时速率
- 使用 MySQL 持久化采样数据与流量增量
- 区分普通终端、Mesh 子路由 / AP 节点和未识别设备（`Others`）
- 支持查看单设备的日 / 月流量、实时速率与历史曲线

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
- Web 界面默认只监听本机；如需局域网访问，请自行设置防火墙并做好访问控制。
