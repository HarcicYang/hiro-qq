# 消息

消息由消息段列表组成。发送接口接收 `list[Element]`，接收事件通过 `msg_chain` 提供同样的消息段列表。

## 发送文本

群聊：

```python
from hiro.client.message.elems import Text

await client.send_grp_msg([Text("晚上好")], group_id)
```

私聊使用好友 UID：

```python
await client.send_friend_msg([Text("晚上好")], user_uid)
```

发送接口返回消息序号 `seq`，后续撤回消息时会用到：

```python
import asyncio

from hiro.client.message.elems import Text

seq = await client.send_grp_msg([Text("五秒后撤回")], group_id)
await asyncio.sleep(5)
await client.recall_grp_msg(group_id, seq)
```

## 组合消息段

一条消息可以组合文本、艾特、表情和引用：

```python
from hiro.client.client import Client
from hiro.client.events.group import GroupMessage
from hiro.client.message.elems import At, Emoji, Quote, Text


async def welcome(client: Client, event: GroupMessage) -> None:
    if event.msg.strip() != "欢迎":
        return

    chain = [
        Quote.build(event),
        At.build(event),
        Text(" 欢迎回来！"),
        Emoji(66),
    ]
    seq = await client.send_grp_msg(chain, event.grp_id)
```

`At.build(event)` 会引用当前消息发送者的 QQ 号和 UID。`Emoji` 的编号是 QQ 内置表情编号。

需要艾特全体成员时：

```python
from hiro.client.message.elems import AtAll

await client.send_grp_msg(
    [AtAll("@全体成员"), Text(" 我宣布个事！")],
    group_id,
)
```

## 消息段类型

| 消息段 | 构造方式 | 说明 |
|--------|----------|------|
| `Text` | `Text("内容")` | 纯文本 |
| `At` | `At("显示文本", uin, uid)` 或 `At.build(event)` | 艾特成员 |
| `AtAll` | `AtAll("@全体成员")` | 艾特全体 |
| `Emoji` | `Emoji(id)` | QQ 表情 |
| `Quote` | `Quote.build(event)` | 引用群消息 |
| `Image` | 上传图片后获得 | 图片 |
| `Audio` | 上传语音后获得 | 语音 |
| `Video` | 上传视频后获得 | 视频 |
| `File` | 上传文件后获得 | 文件消息 |
| `Poke` | `Poke(id)` | 戳一戳消息段 |
| `MarketFace` | `MarketFace(...)` | 商城动画表情 |
| `Json` | `Json(raw)` | JSON 卡片，原始内容为字节串 |
| `MulitMsg` | `MulitMsg(messages=[...])` | 合并转发 |
| `GreyTips` | `GreyTips("内容")` | 灰色提示文本 |
| `Markdown` | `Markdown("内容")` | Markdown 消息 |
| `Keyboard` | `Keyboard(content, bot_appid)` | 机器人按钮 |
| `Raw` | `Raw(data)` | 未解析的原始消息段 |
| `Service` | 接收事件中解析得到 | QQ 服务消息 |

合并转发类的名称是 `MulitMsg`，使用时请保留这个拼写。

## 图片

先上传图片，再把返回的 `Image` 放进消息段列表：

```python
from hiro.client.message.elems import Text

with open("./image.png", "rb") as image:
    elem = await client.upload_grp_image(image, group_id)

await client.send_grp_msg([Text("看图："), elem], group_id)
```

私聊接口：

```python
with open("./image.png", "rb") as image:
    elem = await client.upload_friend_image(image, user_uid)

await client.send_friend_msg([elem], user_uid)
```

`upload_grp_image()` 和 `upload_friend_image()` 还支持：

- `is_emoji=True`：按表情图片上传。
- `summary`：自定义图片预览文字。

## 语音和视频

群聊语音：

```python
with open("./voice.amr", "rb") as voice:
    elem = await client.upload_grp_audio(voice, group_id)

await client.send_grp_msg([elem], group_id)
```

私聊语音：

```python
with open("./voice.amr", "rb") as voice:
    elem = await client.upload_friend_audio(voice, user_uid)

await client.send_friend_msg([elem], user_uid)
```

群聊视频可以同时上传封面：

```python
with open("./video.mp4", "rb") as video, open("./cover.jpg", "rb") as cover:
    elem = await client.upload_grp_video(video, group_id, thumb=cover)

await client.send_grp_msg([elem], group_id)
```

私聊使用 `upload_friend_video()`，参数与群聊版本一致。

## 文件

群文件上传会把文件发送到指定群目录：

```python
with open("./report.pdf", "rb") as file:
    elem = await client.upload_grp_file(
        file,
        group_id,
        target_directory="/",
        file_name="周报.pdf",
    )

print(elem.file_id, elem.file_name, elem.file_size)
```

私聊文件上传会直接发送文件消息：

```python
with open("./report.pdf", "rb") as file:
    elem = await client.upload_friend_file(
        file,
        user_uid,
        file_name="周报.pdf",
    )

print(elem.file_uuid, elem.file_hash, elem.file_name)
```

获取下载地址：

```python
group_url = await client.fetch_grp_file_url(group_id, group_file.file_id)
friend_url = await client.fetch_friend_file_url(
    friend_file.file_uuid,
    friend_file.file_hash,
    user_uid,
)
```

## 合并转发

合并转发由 `MulitMsg` 和多个 `ForwardNode` 组成：

```python
from hiro.client.message.elems import ForwardNode, MulitMsg, Text

forward = MulitMsg(
    messages=[
        ForwardNode(
            content=[Text("第一条消息")],
            sender_uin=client.uin,
            sender_nick="机器人",
        ),
        ForwardNode(
            content=[Text("第二条消息")],
            sender_uin=event.uin,
            sender_nick=event.nickname,
        ),
    ]
)

seq = await client.send_grp_forward_msg(forward, event.grp_id)
print("消息序号：", seq)
print("资源编号：", forward.resid)
```

私聊使用 `send_friend_forward_msg(forward, user_uid)`。

收到合并转发时，消息段会包含 `MulitMsg.resid`。可以根据 `resid` 读取完整节点：

```python
from hiro.client.message.elems import MulitMsg

for elem in event.msg_chain:
    if not isinstance(elem, MulitMsg) or not elem.resid:
        continue

    forward = await client.get_forward_msg(elem.resid, is_group=True)
    for node in forward.messages:
        text = "".join(part.display for part in node.content)
        print(node.sender_nick, node.sender_uin, text)
```

好友合并转发把 `is_group` 设为 `False`。

## 读取消息

获取单条群消息：

```python
messages = await client.get_grp_msg(group_id, seq)
message = messages[0]
```

读取一段群消息：

```python
messages = await client.get_grp_msg(group_id, start_seq, end_seq)
```

获取私聊消息：

```python
messages = await client.get_friend_msg(user_uid, seq)
```

消息对象本身就是 `GroupMessage` 或 `FriendMessage`，字段与事件中的消息一致。

## 撤回消息

```python
await client.recall_grp_msg(group_id, seq)
await client.recall_friend_msg(user_uid, seq)
```

群消息撤回传入群号和消息序号；好友消息撤回传入好友 UID 和消息序号。

## 表情回应和戳一戳

给群消息添加表情回应：

```python
await client.send_grp_reaction(group_id, seq, "👍")
await client.send_grp_reaction(group_id, seq, "👍", is_cancel=True)
```

`content` 可以是单个字符，也可以是 QQ 表情编号。

戳好友：

```python
await client.send_nudge(target_uin)
```

在群里戳成员：

```python
await client.send_nudge(target_uin, grp_id=group_id)
```

## 检查收到的消息段

`event.msg` 适合文本命令，媒体内容从 `msg_chain` 中读取：

```python
from hiro.client.message.elems import Audio, File, Image, Text, Video


async def inspect_message(client: Client, event: GroupMessage) -> None:
    for elem in event.msg_chain:
        if isinstance(elem, Text):
            print("文本：", elem.text)
        elif isinstance(elem, Image):
            print("图片：", elem.display_name, elem.width, elem.height)
        elif isinstance(elem, Audio):
            print("语音：", elem.time, "秒")
        elif isinstance(elem, Video):
            print("视频：", elem.width, elem.height, elem.time)
        elif isinstance(elem, File):
            print("文件：", elem.file_name, elem.file_size)
```

每个消息段都提供 `display` 和 `raw_text`，可以用于日志或简单的文本转换。
