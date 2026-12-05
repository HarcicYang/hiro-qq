# 快速开始

本章从空目录开始，完成安装、登录并运行一个可以回复消息的 QQ 机器人。

## 准备环境

需要安装：

- Python 3.10 或更高版本。
- `uv`，也可以直接使用 `pip`。
- 手机 QQ，用于扫码或处理安全验证。
- 可用的 QQ 签名服务地址和访问令牌。

## 安装依赖

已有 Python 项目时可以添加依赖：

```shell
uv add hiro-qq
```

或者：

```shell
pip install hiro-qq
```

直接修改本仓库时，在仓库根目录同步全部开发依赖：

```shell
uv sync --all-groups --all-extras
```

## 运行第一个机器人

新建 `bot.py`：

```python
import os

from hiro import Hiro
from hiro.client.client import Client
from hiro.client.events.friend import FriendMessage
from hiro.client.events.group import GroupMessage
from hiro.client.message.elems import Text


async def handle_group_message(client: Client, event: GroupMessage) -> None:
    if event.msg.strip() == "ping":
        await client.send_grp_msg([Text("pong")], event.grp_id)


async def handle_friend_message(client: Client, event: FriendMessage) -> None:
    if event.msg.strip() == "ping":
        await client.send_friend_msg([Text("pong")], event.from_uid)


bot = Hiro(
    uin=int(os.environ["QQ_UIN"]),
    protocol="linux",
    sign_url=os.environ["QQ_SIGN_URL"],
    use_ipv6=False,
    use_optimum=True,
)

bot.subscribe(GroupMessage, handle_group_message)
bot.subscribe(FriendMessage, handle_friend_message)

if __name__ == "__main__":
    bot.launch()
```

填写账号和签名地址后运行：

```shell
QQ_UIN=123456789 \
QQ_SIGN_URL='https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign' \
uv run python bot.py
```

使用 `pip` 环境时，将最后一行换成：

```shell
python bot.py
```

首次启动会显示二维码。扫码完成后，控制台会输出登录和注册信息。此时在群里或私聊中发送 `ping`，机器人会回复
`pong`。

## 使用现有事件循环

`Hiro.launch()` 会调用 `asyncio.run()`，适合直接作为程序入口。如果机器人需要和已有的异步服务一起运行，
改为等待 `Hiro.run()`：

```python
import asyncio


async def main() -> None:
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())
```

也可以把 `bot.run()` 放进现有的任务管理器中。

## 登录文件

默认情况下，登录过程会在当前工作目录生成两个文件：

| 文件 | 内容 |
|------|------|
| `device.json` | 设备标识和 Android 设备信息 |
| `sig.bin` | 登录票据、序列号和会话状态 |

两个文件都应当视为账号凭据，不要提交到 Git，也不要发给他人。仓库的 `.gitignore` 已经忽略它们。

需要更换保存位置时，可以在创建 `Hiro` 时指定：

```python
bot = Hiro(
    uin=123456789,
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
    device_info_path="./data/device.json",
    signinfo_path="./data/sig.bin",
)
```

不同 QQ 账号应使用不同的登录文件。首次登录成功后，后续启动会尝试复用 `sig.bin` 中的会话；会话失效时，
Hiro QQ 会回到扫码或密码登录流程。

## 日志

不安装额外日志组件时，Hiro QQ 使用 Python 标准库输出日志。安装 `loguru` 可选依赖后，可以启用带颜色的日志：

```shell
uv add 'hiro-qq[loguru]'
```

```python
from hiro import Hiro, install_loguru

install_loguru()
bot = Hiro(
    uin=123456789,
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
)
bot.log.set_level("DEBUG")
```

常用日志级别包括 `DEBUG`、`INFO`、`WARNING`、`ERROR` 和 `CRITICAL`。开发协议功能时使用 `DEBUG`，
长期运行通常使用 `INFO`。

## 下一步

- 需要密码登录、Android 协议或自定义签名时，阅读[登录与会话](login.md)。
- 想知道有哪些事件和字段时，阅读[事件](events.md)。
- 需要发送图片、文件或合并转发时，阅读[消息](messages.md)。
- 想查询群成员、管理群聊或获取消息历史时，阅读[接口](api.md)。
