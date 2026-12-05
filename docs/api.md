# 接口

`Client` 类提供消息、群聊、好友、媒体和账号相关接口。除属性和少量辅助方法外，所有网络接口均为异步，都需要使用 `await`。

事件处理器中的第一个参数就是当前 `Client`。在事件处理器之外，可以通过 `bot.client` 访问登录后的客户端。

## 账号属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `client.uin` | `int` | 当前账号 QQ 号 |
| `client.uid` | `str` | 当前账号 UID |
| `client.app_info` | `AppInfo` | 当前协议参数 |
| `client.device_info` | `DeviceInfo` | 当前设备参数 |
| `client.online` | `asyncio.Event` | 在线状态事件 |
| `client.using_ipv6` | `bool` | 当前连接是否使用 IPv6 |

## 账户与资料

| 方法 | 说明 |
|------|------|
| `await client.get_user_info(uid_or_uin)` | 按 UID 或 QQ 号获取用户资料，也支持传入列表 |
| `await client.get_friend_list()` | 获取好友列表 |
| `await client.friend_like(uid, count)` | 给好友点赞 |
| `await client.set_nickname(nickname)` | 修改当前账号昵称 |
| `await client.set_bio(bio)` | 修改个性签名 |
| `await client.set_avatar(image)` | 修改头像 |
| `await client.set_friend_request(uid, accept)` | 接受或拒绝好友申请 |

获取用户资料：

```python
user = await client.get_user_info(event.uid)
print(user.name, user.qid, user.personal_sign)
```

批量查询：

```python
users = await client.get_user_info(["uid1", "uid2"])
for user in users:
    print(user.name)
```

`get_user_info()` 接受 UID 字符串或 QQ 号整数。传入列表时返回 `list[UserInfo]`，传入单值时返回
`UserInfo`。

点赞：

```python
await client.friend_like(event.uid, 10)
```

## 消息

| 方法 | 说明 |
|------|------|
| `await client.send_grp_msg(chain, grp_id)` | 发送群消息，返回 `seq` |
| `await client.send_friend_msg(chain, uid)` | 发送私聊消息，返回 `seq` |
| `await client.send_grp_forward_msg(forward, grp_id)` | 发送群合并转发，返回 `seq` |
| `await client.send_friend_forward_msg(forward, uid)` | 发送私聊合并转发，返回 `seq` |
| `await client.get_grp_msg(grp_id, start, end=0)` | 读取群消息 |
| `await client.get_friend_msg(uid, start, end=0)` | 读取私聊消息 |
| `await client.get_forward_msg(resid, is_group=True)` | 读取合并转发内容 |
| `await client.recall_grp_msg(grp_id, seq)` | 撤回群消息 |
| `await client.recall_friend_msg(uid, seq)` | 撤回私聊消息 |
| `await client.get_friend_latest_seq(uid)` | 获取私聊最新序号 |
| `await client.get_group_last_seq(grp_id)` | 获取群聊最新序号 |

消息段的构造与发送示例见[消息](messages.md)。

## 群聊

### 群和成员

| 方法 | 说明 |
|------|------|
| `await client.get_grp_list()` | 获取已加入的群 |
| `await client.get_grp_members(grp_id, next_key=None)` | 分页获取群成员 |
| `await client.get_grp_member_info(grp_id, uid)` | 获取单个群成员资料 |
| `await client.invite_grp_member(grp_id, uids)` | 邀请成员入群 |
| `await client.leave_grp(grp_id)` | 退出群聊 |
| `await client.kick_grp_member(grp_id, uin)` | 移出群成员 |

分页读取群成员：

```python
members = await client.get_grp_members(event.grp_id)
for member in members.body:
    print(member.account.uin, member.account.uid)

if members.next_key:
    next_page = await client.get_grp_members(
        event.grp_id,
        members.next_key.decode(),
    )
```

每次请求返回一部分成员，`next_key` 为空时表示已经读到末尾。

查询单个成员：

```python
rsp = await client.get_grp_member_info(group_id, user_uid)
member = rsp.body[0]
```

邀请成员：

```python
await client.invite_grp_member(group_id, [user_uid])
```

也可以使用 `{uid: uin}` 字典传入多个成员。

### 群资料与权限

| 方法 | 说明 |
|------|------|
| `await client.rename_grp_name(grp_id, name)` | 修改群名称 |
| `await client.rename_grp_member(grp_id, uid, name)` | 修改群名片 |
| `await client.set_grp_special_title(grp_id, uid, title)` | 设置群成员专属头衔 |
| `await client.set_grp_admin(grp_id, uid, is_set)` | 设置或取消管理员 |
| `await client.set_mute_grp(grp_id, enable)` | 开启或关闭全员禁言 |
| `await client.set_mute_member(grp_id, uin, duration)` | 禁言群成员 |
| `await client.kick_grp_member(grp_id, uin, permanent=False)` | 移出群成员 |
| `await client.set_essence(grp_id, seq, rand, is_remove=False)` | 设置或移除精华消息 |

修改群名片：

```python
await client.rename_grp_member(
    event.grp_id,
    event.uid,
    "新名片",
)
```

设置管理员：

```python
await client.set_grp_admin(
    event.grp_id,
    event.uid,
    is_set=True,
)
```

禁言成员：

```python
await client.set_mute_member(
    event.grp_id,
    event.uin,
    10 * 60,
)
```

禁言时长单位为秒。

设置精华消息时使用消息的 `seq` 和 `rand`：

```python
await client.set_essence(
    event.grp_id,
    event.seq,
    event.rand,
)
```

### 群申请

| 方法 | 说明 |
|------|------|
| `await client.fetch_grp_request(count=20)` | 获取群申请 |
| `await client.set_grp_request(grp_id, grp_req_seq, ev_type, action, reason="")` | 处理群申请 |

`action=1` 表示同意，`action=2` 表示拒绝，`action=3` 表示忽略。`ev_type` 和 `grp_req_seq` 来自
`fetch_grp_request()` 的结果。

### 群互动

| 方法 | 说明 |
|------|------|
| `await client.send_grp_reaction(grp_id, seq, content, is_cancel=False)` | 添加或取消表情回应 |
| `await client.send_nudge(uin, grp_id=0)` | 戳一戳；`grp_id=0` 时戳好友 |
| `await client.set_grp_bot_hd(grp_id, bot_id, data_1="", data_2="")` | 设置群机器人快捷入口 |
| `await client.set_c2c_bot_hd(bot_id, data_1="", data_2="")` | 设置私聊机器人快捷入口 |

## 媒体

### 上传

| 方法 | 说明 |
|------|------|
| `await client.upload_grp_image(image, grp_id)` | 上传群图片 |
| `await client.upload_friend_image(image, uid)` | 上传私聊图片 |
| `await client.upload_grp_audio(voice, grp_id)` | 上传群语音 |
| `await client.upload_friend_audio(voice, uid)` | 上传私聊语音 |
| `await client.upload_grp_video(file, grp_id, thumb=None)` | 上传群视频 |
| `await client.upload_friend_video(file, uid, thumb=None)` | 上传私聊视频 |
| `await client.upload_grp_file(file, grp_id, target_directory="/", file_name=None)` | 上传群文件 |
| `await client.upload_friend_file(file, uid, file_name=None)` | 上传并发送私聊文件 |
| `await client.set_avatar(image)` | 上传当前账号头像 |

所有上传接口都接收二进制文件对象，例如 `open(path, "rb")` 返回的对象；部分接口需要在发送媒体/文件形消息时使用。

### 链接与下载

| 方法 | 说明 |
|------|------|
| `await client.fetch_grp_file_url(grp_id, file_id)` | 获取群文件下载地址 |
| `await client.fetch_friend_file_url(file_uuid, file_hash, uid)` | 获取私聊文件下载地址 |
| `await client.fetch_audio_url(file_key, gid=0, uid="")` | 获取语音下载地址 |
| `await client.fetch_video_url(node, gid=0, uid="")` | 获取视频下载地址 |
| `await client.down_grp_audio(audio, grp_id)` | 下载群语音到 `BytesIO` |
| `await client.down_friend_audio(audio)` | 下载私聊语音到 `BytesIO` |
| `await client.fetch_image_url(bus_type, node, gid=0, uid="")` | 获取图片下载地址 |

`fetch_image_url()` 的 `bus_type=10` 表示私聊图片，`bus_type=20` 表示群图片。
图片和视频地址接口会用到接收消息段中的资源节点。

## 凭据

| 方法 | 说明 |
|------|------|
| `await client.get_cookies(domains)` | 获取指定域名的 pskey |
| `await client.get_skey()` | 获取 skey |
| `await client.get_csrf_token()` | 获取 CSRF Token |
| `await client.get_rkey()` | 获取图片和文件使用的 rkey |
| `await client.get_marketface_key(face_id, face_md5)` | 获取商城表情资源 key |

`get_rkey()` 返回 `(私聊 rkey, 群聊 rkey)`：

```python
private_rkey, group_rkey = await client.get_rkey()
```

获取 pskey：

```python
cookies = await client.get_cookies(["qzone.qq.com"])
```

凭据属于账号私有信息，只应保存在受信任的服务中。

## 底层请求

需要调用尚未封装成方法的 QQ 服务时，可以使用：

| 方法 | 说明 |
|------|------|
| `await client.send_uni_packet(cmd, buf)` | 发送 SSO 指令并等待响应 |
| `await client.send_oidb_svc(cmd, sub_cmd, buf, reserved=0)` | 发送 OIDB 请求 |

这类接口接收原始命令名和 Protobuf 字节，返回值是解码后的响应或 SSOPacket。业务开发优先使用前面的高层接口。

查看客户端的事件和推送对象：

```python
print(client.events)
print(client.push_deliver)
```

## 停止客户端

```python
await client.stop()
```

`stop()` 会关闭网络连接并取消客户端任务。从事件处理器中主动退出时，可以先调用 `stop()`，再让事件循环结束。
