# 开发

本章面向修改协议实现、补充接口或维护文档的开发者。

## 获取源码

```shell
git clone https://github.com/MajoMachina/hiro-qq.git
cd hiro-qq
uv sync --all-groups --all-extras
```

也可以使用 `pip` 创建可编辑安装：

```shell
pip install -e '.[loguru]'
```

## 本地运行

仓库根目录的 `main.py` 可能有点杂，什么 example 和 test 都有，凑活看吧（）

示例中的部分文件路径按作者环境编写，运行前需要修改。启动示例：

```shell
LAGRANGE_UIN=114514 \
LAGRANGE_SIGN_URL='https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign' \
uv run python main.py
```

编写自己的程序时，可以参考[快速开始](quickstart.md)。

## 检查命令

提交代码前运行：

```shell
uv run ruff check .
uv run ruff format --check .
uv run pyrefly check
git diff --check
```

需要自动格式化时：

```shell
uv run ruff format .
```

持续集成使用 Python 3.10，并执行 Ruff 检查和 Pyrefly 类型检查。提交代码时应保持这些检查通过。

## 构建

构建源码包和 wheel：

```shell
uv build
```

构建结果位于 `dist/`。构建配置使用 `uv_build`，Python 包名为 `hiro`，发行包名为 `hiro-qq`。

## 目录结构

| 路径 | 内容 |
|------|------|
| `hiro/__init__.py` | `Hiro` 顶层入口、登录编排和事件订阅 |
| `hiro/client/client.py` | 客户端公开接口、消息发送、群聊和好友操作 |
| `hiro/client/base.py` | 登录流程、基础封包、心跳和在线状态 |
| `hiro/client/event.py` | 事件订阅与任务分发 |
| `hiro/client/events/` | 群、好友和服务事件的数据类 |
| `hiro/client/message/` | 消息段、编码器、解码器和消息类型 |
| `hiro/client/highway/` | 图片、语音、视频和文件上传下载 |
| `hiro/client/network.py` | TCP 连接、封包收发和重连 |
| `hiro/client/wtlogin/` | 二维码、密码、Android 和 TLV 登录流程 |
| `hiro/client/server_push/` | 服务器推送解析和事件路由 |
| `hiro/pb/` | QQ 协议使用的 Protobuf 与数据结构 |
| `hiro/info/` | 应用协议、设备信息和登录会话 |
| `hiro/utils/` | 日志、HTTP、二进制、加密和签名工具 |
