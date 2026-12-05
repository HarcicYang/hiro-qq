# 事件

事件是机器人接收 QQ 动态的入口。业务代码按事件类型订阅异步处理器，处理器收到当前客户端和事件对象。

## 订阅事件

处理器必须接收两个参数：

```python
from hiro.client.client import Client
from hiro.client.events.group import GroupMessage


async def handle_group_message(client: Client, event: GroupMessage) -> None:
    print(event.grp_name, event.nickname, event.msg)


bot.subscribe(GroupMessage, handle_group_message)
```

`bot` 是 `Hiro` 实例。事件订阅需要在 `bot.launch()` 或 `await bot.run()` 之前完成。

事件处理器会作为独立任务执行，因此可以安全地等待网络请求。一个事件类型对应一个处理器；发送消息、查询成员等
操作直接使用处理器收到的 `client`。

## 消息事件

### 群消息

`GroupMessage` 表示群聊中的新消息：

```python
from hiro.client.events.group import GroupMessage
from hiro.client.message.elems import Text


async def repeat_group_message(client: Client, event: GroupMessage) -> None:
    if event.msg.startswith("复读 "):
        await client.send_grp_msg(
            [Text(event.msg.removeprefix("复读 "))],
            event.grp_id,
        )
```

常用字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `grp_id` | `int` | 群号 |
| `grp_name` | `str` | 群名称 |
| `uin` | `int` | 发送者 QQ 号 |
| `uid` | `str` | 发送者 UID |
| `nickname` | `str` | 发送者群名片或昵称 |
| `msg` | `str` | 由消息段整理出的文本 |
| `msg_chain` | `list[Element]` | 原始消息段列表 |
| `seq` | `int` | 群消息序号 |
| `time` | `int` | 消息时间戳 |
| `rand` | `int` | 消息随机值 |
| `is_bot` | `bool` | 发送者是否为机器人 |

`event.msg` 适合做命令匹配。处理图片、引用、文件等复杂内容时，请遍历 `event.msg_chain`，详见[消息](messages.md)。

### 好友消息

`FriendMessage` 表示好友私聊中的新消息：

```python
from hiro.client.events.friend import FriendMessage
from hiro.client.message.elems import Text


async def answer_friend(client: Client, event: FriendMessage) -> None:
    if event.msg.strip() == "hello":
        await client.send_friend_msg([Text("你好")], event.from_uid)
```

常用字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `from_uin` | `int` | 发送者 QQ 号 |
| `from_uid` | `str` | 发送者 UID，回复私聊消息时使用 |
| `to_uin` | `int` | 接收者 QQ 号 |
| `to_uid` | `str` | 接收者 UID |
| `msg` | `str` | 文本内容 |
| `msg_chain` | `list[Element]` | 消息段列表 |
| `seq` | `int` | 私聊消息序号 |
| `client_seq` | `int` | 发送端消息序号 |
| `rand` | `int` | 消息随机值 |
| `timestamp` | `int` | 消息时间戳 |

## 群事件

群事件按业务场景分为成员变化、权限变化、消息互动和群资料变化：

| 事件 | 常用字段 | 说明 |
|------|----------|------|
| `GroupRecall` | `grp_id`、`uid`、`seq`、`operator_id` | 群消息撤回 |
| `GroupNudge` | `grp_id`、`sender_uin`、`target_uin`、`action` | 群内戳一戳 |
| `GroupSign` | `grp_id`、`uin`、`nickname` | 群打卡 |
| `GroupMuteMember` | `grp_id`、`operator_uid`、`target_uid`、`duration` | 群禁言变化 |
| `GroupMemberJoinRequest` | `grp_id`、`uid`、`invitor_uid`、`answer` | 入群申请 |
| `GroupAdminChange` | `grp_id`、`uid`、`is_set` | 管理员设置或取消 |
| `GroupMemberJoined` | `grp_id`、`uid`、`join_type`、`operator_uid` | 成员加入 |
| `GroupMemberQuit` | `grp_id`、`uin`、`uid`、`exit_type` | 成员离开；可用 `is_kicked` 判断是否被踢 |
| `GroupMemberGotSpecialTitle` | `grp_id`、`member_uin`、`special_title` | 成员获得专属头衔 |
| `GroupNameChanged` | `grp_id`、`name_new`、`operator_uid` | 群名称变化 |
| `GroupReaction` | `grp_id`、`uid`、`seq`、`emoji_id` | 群消息表情回应 |
| `GroupAlbumUpdate` | `grp_id`、`image_id`、`timestamp` | 群相册更新 |
| `GroupInvite` | `grp_id`、`invitor_uid` | 群邀请 |
| `GroupMemberJoinedByInvite` | `grp_id`、`invitor_uin`、`uin` | 成员通过邀请加入 |
| `GroupSelfJoined` | `grp_id`、`op_uid` | 机器人加入群聊 |
| `GroupSelfRequireReject` | `grp_id`、`message` | 机器人入群申请被拒绝 |
| `GroupBotAdded` | `grp_id`、`bot_uid` | 群内添加机器人 |
| `GroupBotJoined` | `grp_id`、`opqq_uin`、`nick_name`、`robot_name` | 机器人加入群聊 |
| `BotGrayTip` | `grp_id`、`content` | 机器人相关群灰条消息 |

导入路径：

```python
from hiro.client.events.group import (
    BotGrayTip,
    GroupAdminChange,
    GroupAlbumUpdate,
    GroupBotAdded,
    GroupBotJoined,
    GroupInvite,
    GroupMemberGotSpecialTitle,
    GroupMemberJoinRequest,
    GroupMemberJoined,
    GroupMemberJoinedByInvite,
    GroupMemberQuit,
    GroupMuteMember,
    GroupNameChanged,
    GroupNudge,
    GroupReaction,
    GroupRecall,
    GroupSelfJoined,
    GroupSelfRequireReject,
    GroupSign,
)
```

### 处理表情回应

`GroupReaction` 同时提供来源消息序号和回应状态：

```python
from hiro.client.events.group import GroupReaction


async def handle_reaction(client: Client, event: GroupReaction) -> None:
    action = "添加" if event.is_increase else "取消"
    print(
        f"群 {event.grp_id} 的消息 {event.seq} "
        f"{action}了表情 {event.emoji_id}，当前数量：{event.emoji_count}"
    )
```

### 处理入群申请

先读取事件中的申请信息，再把申请序号传给群申请接口：

```python
from hiro.client.events.group import GroupMemberJoinRequest


async def handle_join_request(client: Client, event: GroupMemberJoinRequest) -> None:
    print(f"{event.uid} 申请加入 {event.grp_id}：{event.answer or '无验证信息'}")
```

群申请和好友申请的处理接口见[接口](api.md)。

## 好友事件

| 事件 | 常用字段 | 说明 |
|------|----------|------|
| `FriendRecall` | `from_uid`、`seq`、`rand`、`timestamp` | 好友撤回消息 |
| `FriendRequest` | `from_uid`、`to_uid`、`message`、`source` | 收到好友申请 |
| `FriendPoke` | `sender_uid`、`target_uid`、`action` | 好友戳一戳 |
| `FriendRequestFinished` | `result` | 好友申请处理完成 |
| `FriendAddNotify` | `status`、`timestamp`、`source` | 好友添加通知 |

```python
from hiro.client.events.friend import FriendRequest


async def handle_friend_request(client: Client, event: FriendRequest) -> None:
    print(f"{event.from_uid} 请求添加好友：{event.message}")
    await client.set_friend_request(event.from_uid, accept=True)
```

## 服务事件

| 事件 | 常用字段 | 说明 |
|------|----------|------|
| `ClientOnline` | 无 | 登录并注册成功 |
| `ClientOffline` | `recoverable` | 客户端离线 |
| `ServerKick` | `title`、`tips` | 当前账号被服务器踢下线 |
| `OtherClientInfo` | `clients` | 其他在线设备 |

`OtherClientInfo.clients` 中每一项包含 `sub_id`、`os_name` 和 `device_name`。连接状态处理示例见
[登录与会话](login.md#登录回调)。

## 遍历消息段

文本命令可以使用 `event.msg`，需要检查图片、文件或合并转发时遍历消息段：

```python
from hiro.client.message.elems import File, Image


async def inspect_group_message(client: Client, event: GroupMessage) -> None:
    for elem in event.msg_chain:
        if isinstance(elem, Image):
            print("收到图片：", elem.display_name)
        elif isinstance(elem, File):
            print("收到文件：", elem.file_name)
```

每种消息段能够提供的信息见[消息](messages.md#消息段类型)。
