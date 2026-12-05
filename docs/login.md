# 登录与会话

登录由 `Hiro` 负责准备设备信息、协议参数、签名器、验证码处理和会话保存。业务代码只需要选择协议并提供
签名服务，然后启动机器人。

## 最简登录

```python
from hiro import Hiro

bot = Hiro(
    uin=123456789,
    protocol="linux",
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
)

bot.launch()
```

首次运行时没有本地会话，Hiro QQ 会打印二维码。扫码成功后生成 `device.json` 和 `sig.bin`。再次运行时，
只要会话仍然有效，就会直接进入在线状态。

## 协议类型

`protocol` 用于选择内置的客户端参数：

| 取值 | 说明 |
|------|------|
| `linux` | 默认值，使用 Linux QQ 参数 |
| `windows` | 使用 Windows QQ 参数 |
| `macos` | 使用 macOS QQ 参数 |
| `android_phone` | 使用 Android 手机 QQ 9.1.60 参数 |
| `android_pad` | 使用 Android 平板 QQ 9.3.70 参数 |
| `custom` | 从 JSON 文件读取自定义协议参数 |

PC 和 Android 协议使用不同的登录封包与签名接口。更换协议时，也要使用支持对应平台的签名服务。

Android 协议使用密码登录。PC 协议既可以使用二维码，也可以使用密码。

## 扫码登录

不传入密码时，`Client.login()` 会请求二维码并打印到终端：

```python
await client.login()
```

登录前会生成二维码图片和跳转链接。需要保存图片时传入 `qrcode_path`：

```python
await client.login(qrcode_path="./qrcode.png")
```

生成图片后，可以打开文件扫码。二维码登录会持续查询扫码状态，确认登录后自动完成注册。

## 密码登录

`Hiro.run()` 默认调用无参数的 `Client.login()`，因此直接启动时使用扫码登录。需要密码登录时，可以覆盖
`Hiro.login()`，把密码传给客户端：

```python
import os

from hiro import Hiro
from hiro.client.client import Client


class LoginHiro(Hiro):
    async def login(self, client: Client) -> bool:
        if self.im.sig_info.d2 and await client.register():
            return True

        password = os.environ.get("QQ_PASSWORD", "")
        return await client.login(
            password=password,
            qrcode_path=None if password else "./qrcode.png",
        )


bot = LoginHiro(
    uin=int(os.environ["QQ_UIN"]),
    protocol="linux",
    sign_url=os.environ["QQ_SIGN_URL"],
)
bot.launch()
```

这里保留了已有会话的快速注册路径。没有有效会话时，如果设置了 `QQ_PASSWORD` 就进行密码登录，
否则保存并显示二维码。

密码登录遇到图形验证码时，Hiro QQ 会把处理结果交给 `captcha_resolver`。Android 协议遇到短信验证时，
会输出手机号和验证地址，并在终端请求短信验证码。

## 签名服务

QQ 登录和部分消息请求需要签名。`sign_url` 是一个包含访问令牌的完整 URL，令牌写在 URL 的用户名部分：

```text
https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign
```

访问令牌只应保存在环境变量或私有配置中。不要把真实地址提交到公开仓库。

PC 协议通常传入完整的签名接口地址。Android 协议传入签名服务根地址，库会根据协议访问签名接口，并在需要时
继续请求 `/energy` 和 `/get_tlv553`：

```text
https://YOUR_TOKEN@sign.example.com
```

签名服务的接口格式可以参考 [Lagrange SignApiGuide](https://github.com/LagrangeDev/SignApiGuide)，但请注意，
**NTQQ PC 的签名服务与 Android 不可通用**。

## 获取 `AppInfo`

部分签名服务会返回当前可用的 QQ 应用参数。把 `fetch_appinfo` 设为 `True` 后，启动时会先向签名服务查询，
失败时使用内置参数：

```python
bot = Hiro(
    uin=123456789,
    protocol="linux",
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
    fetch_appinfo=True,
)
```

通常保持默认值 `False` 即可。签名服务升级和内置参数不一致时，再开启这项功能。

## 自定义协议

内置参数不适用时，可以把 `protocol` 设为 `custom`，并使用 `custom_protocol_path` 指向自己的 JSON 文件：

```python
bot = Hiro(
    uin=123456789,
    protocol="custom",
    custom_protocol_path="./protocol.json",
    sign_url="https://YOUR_TOKEN@example.com/api/sign/sec-sign",
)
```

`protocol.json` 的字段与 `AppInfo` 对应。一个 Linux 示例：

```json
{
  "os": "Linux",
  "kernel": "Linux",
  "vendor_os": "linux",
  "current_version": "3.2.26-46494",
  "misc_bitmap": 32764,
  "pt_version": "2.0.0",
  "pt_os_version": 19,
  "package_name": "com.tencent.qq",
  "wtlogin_sdk": "nt.wtlogin.0.0.1",
  "app_id": 1600001615,
  "sub_app_id": 537345891,
  "app_id_qrcode": 13697054,
  "app_client_version": 46494,
  "main_sigmap": 169742560,
  "sub_sigmap": 0,
  "nt_login_type": 1,
  "qua": "V1_LNX_NQ_3.2.26_46494_GW_B"
}
```

自定义参数需要和签名服务使用的协议版本保持一致。

## 自定义签名器

签名逻辑运行在当前进程时，通过 `custom_sign_provider` 传入一个工厂函数。工厂函数会收到签名地址、QQ 号、
设备 `guid` 和协议 `qua`，并返回真正的异步签名函数：

```python
def make_sign_provider(sign_url: str, uin: int, guid: str, qua: str):
    async def get_sign(cmd: str, seq: int, buf: bytes) -> dict:
        if cmd not in {
            "wtlogin.trans_emp",
            "wtlogin.login",
            "MessageSvc.PbSendMsg",
        }:
            return {}

        # 在这里计算或请求签名。
        return {
            "sign": "签名十六进制",
            "token": "令牌十六进制",
            "extra": "扩展数据十六进制",
        }

    return get_sign
```

传给 `Hiro`：

```python
from hiro import Hiro

bot = Hiro(
    uin=123456789,
    protocol="linux",
    custom_sign_provider=make_sign_provider,
)
```

返回空字典表示当前请求不附加签名。`sign`、`token` 和 `extra` 使用十六进制字符串。

## 验证码

项目目前提供验证码服务。需要使用自己的验证码服务时，
可以替换`captcha_service`：

```python
bot = Hiro(
    uin=123456789,
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
    captcha_service="https://captcha.example.com",
)
```

也可以直接提供异步解析函数：

```python
async def resolve_captcha(url: str) -> tuple[str, str]:
    ticket = await my_captcha_service(url)
    rand_str = ""
    return ticket, rand_str


bot = Hiro(
    uin=123456789,
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
    captcha_resolver=resolve_captcha,
)
```

解析函数返回 `(ticket, rand_str)`。传入 `captcha_resolver` 后优先使用它；传入
`captcha_service=None` 可以关闭内置在线服务，此时未提供解析函数会在终端请求输入。

## 网络选项

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `use_ipv6` | `True` | 是否允许 IPv6 |
| `use_optimum` | `False` | 是否启用优化网络连接 |

网络无法连接时，可以先设置 `use_ipv6=False`。`use_optimum=True` 会尝试更快的连接方式，
这在海外服务器上常常有较大帮助。

```python
bot = Hiro(
    uin=123456789,
    sign_url="https://YOUR_TOKEN@sign.example.com/api/sign/sec-sign",
    use_ipv6=False,
    use_optimum=True,
)
```

## 登录回调

登录和注册完成后会触发 `ClientOnline`。断线时会触发 `ClientOffline`，被服务器踢下线时触发 `ServerKick`：

```python
from hiro.client.events.service import ClientOffline, ClientOnline, ServerKick


async def on_online(client, event: ClientOnline) -> None:
    print(f"已上线：{client.uin}")


async def on_offline(client, event: ClientOffline) -> None:
    if not event.recoverable:
        await client.stop()


async def on_kick(client, event: ServerKick) -> None:
    print(f"被服务器踢下线：{event.title} {event.tips}")
    await client.stop()


bot.subscribe(ClientOnline, on_online)
bot.subscribe(ClientOffline, on_offline)
bot.subscribe(ServerKick, on_kick)
```
