import json
from dataclasses import dataclass, field
from xml.dom import minidom
import zlib
from typing import TYPE_CHECKING, cast, Literal
from collections.abc import Sequence

from lagrange.client.events.group import GroupMessage
from lagrange.client.events.friend import FriendMessage
from lagrange.pb.message.msg_push import MsgPushBody
from lagrange.pb.message.rich_text import Elems, RichText

from . import elems
from .types import Element
from lagrange.utils.binary.reader import Reader
from lagrange.utils.binary.protobuf import proto_encode
from lagrange.pb.message.rich_text.elems import GroupFileExtra, FileExtra, PBKeyboard
from lagrange.pb.highway.comm import FileInfo, IndexNode, MsgInfo

if TYPE_CHECKING:
    from lagrange.client.client import Client


@dataclass
class ForwardContext:
    messages_by_file: dict[str, list[MsgPushBody]]
    cache: dict[str, list[elems.ForwardNode]] = field(default_factory=dict)
    visiting: set[str] = field(default_factory=set)


def _parse_multimsg_json(content: bytes) -> elems.MulitMsg | None:
    try:
        data = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return None

    if not isinstance(data, dict):
        return None

    if data.get("app") != "com.tencent.multimsg":
        return None

    meta = data.get("meta")
    if not isinstance(meta, dict):
        meta = {}

    detail = meta.get("detail")
    if not isinstance(detail, dict):
        detail = {}

    extra_file_name = ""
    extra = data.get("extra")
    extra_data = None
    if isinstance(extra, str) and extra.strip():
        try:
            extra_data = json.loads(extra)
        except json.JSONDecodeError:
            pass
    elif isinstance(extra, dict):
        extra_data = extra

    if isinstance(extra_data, dict) and isinstance(extra_data.get("filename"), str):
        extra_file_name = extra_data["filename"]

    uniseq = detail.get("uniseq")
    if not isinstance(uniseq, str):
        uniseq = ""

    file_name = extra_file_name or uniseq
    resid = detail.get("resid")
    if not isinstance(resid, str) or not resid:
        resid = None

    return elems.MulitMsg(messages=[], resid=resid, file_name=file_name)


async def parse_forward_nodes(
    client: "Client",
    context: ForwardContext,
    file_name: str = "MultiMsg",
) -> list[elems.ForwardNode]:
    if file_name in context.cache:
        return context.cache[file_name]
    if file_name in context.visiting:
        return []

    context.visiting.add(file_name)
    nodes: list[elems.ForwardNode] = []
    try:
        for elem in context.messages_by_file.get(file_name, []):
            rsp_grp = elem.response_head.rsp_grp
            forward = elem.content_head.forward
            nodes.append(
                elems.ForwardNode(
                    content=list(await parse_msg_new(client, elem, forward_context=context)),
                    sender_uin=elem.response_head.from_uin or 0,
                    sender_nick=rsp_grp.sender_name if rsp_grp else "",
                    sender_avatar_url=forward.avatar_url if forward else "",
                    timestamp=elem.content_head.timestamp,
                )
            )
    finally:
        context.visiting.remove(file_name)
    context.cache[file_name] = nodes
    return nodes


async def _attach_nested_forward(
    client: "Client",
    forward: elems.MulitMsg,
    context: ForwardContext | None,
) -> None:
    if context is None or forward.resid or not forward.file_name:
        return
    normalized = forward.file_name.removeprefix("MultiMsg_").casefold()
    if not normalized:
        return
    for file_name in context.messages_by_file:
        if file_name.removeprefix("MultiMsg_").casefold() == normalized:
            forward.messages = await parse_forward_nodes(client, context, file_name)
            return


def parse_msg_info(pb: MsgPushBody) -> tuple[int, str, int, int, int]:
    message = pb.message
    if message is None:
        raise ValueError("message is missing")

    user_id = pb.response_head.from_uin or 0
    uid = pb.response_head.from_uid or ""
    seq = pb.content_head.seq
    time = pb.content_head.timestamp
    rand = (message.body.attrs or {}).get(3, -1) if message.body else -1

    return user_id, uid, seq, time, rand


def parse_friend_info(pkg: MsgPushBody) -> tuple[int, str, int, str]:
    info = pkg.response_head
    from_uin = info.from_uin or 0
    from_uid = info.from_uid or ""
    to_uin = info.to_uin or 0
    to_uid = info.to_uid or ""

    return from_uin, from_uid, to_uin, to_uid


def _file_info_from_index(index: IndexNode) -> FileInfo:
    if index.info is None:
        raise ValueError("file info is missing")
    return index.info


def _is_legacy_image(raw: Elems | None) -> bool:
    return bool(raw and (raw.custom_face or raw.not_online_image))


def _is_nt_image(raw: Elems | None) -> bool:
    return bool(raw and raw.common_elem and raw.common_elem.service_type == 48 and raw.common_elem.bus_type in (10, 20))


def _prefer_nt_images(content: list[Elems]) -> list[Elems]:
    if not content:
        return content
    empty = Elems()
    preferred: list[Elems] = []
    for index, raw in enumerate(content):
        if _is_legacy_image(raw):
            following = next((item for item in content[index + 1 :] if item and item != empty), None)
            if _is_nt_image(following):
                continue
        preferred.append(raw)
    return preferred


async def parse_msg_new(
    client: "Client",
    pkg: MsgPushBody,
    fri_id: str | None = None,
    grp_id: int | None = None,
    forward_context: ForwardContext | None = None,
) -> Sequence[Element]:
    message = pkg.message
    if message is None:
        return []
    if not message.body:
        if pkg.content_head.sub_type == 4:
            if message.buf2 is None:
                raise ValueError("file message body is missing")
            data = FileExtra.decode(message.buf2)
            file = data.file
            if (
                file.file_size is None
                or file.file_name is None
                or file.file_md5 is None
                or file.file_uuid is None
                or file.file_hash is None
            ):
                raise ValueError("file message is missing required fields")
            f = elems.File.pri_paste_build(
                file_size=file.file_size,
                file_name=file.file_name,
                file_md5=file.file_md5,
                file_uuid=file.file_uuid,
                file_hash=file.file_hash,
            )
            f.file_url = await client.fetch_friend_file_url(file.file_uuid, file.file_hash, client.uid)
            return [f]
        return []
    rich: RichText = message.body
    if rich.ptt:
        ptt = rich.ptt
        file_key = ptt.group_file_key if ptt.group_file_key else ptt.friend_file_key
        if file_key is None:
            raise ValueError("audio file key is missing")
        return [
            elems.Audio(
                name=ptt.name,
                size=ptt.size,
                id=ptt.file_id or 0,
                md5=ptt.md5,
                time=ptt.time,
                file_key=file_key,
                qmsg=None,
                url=await client.fetch_audio_url(file_key, uid=fri_id or "", gid=grp_id or 0),
            )
        ]
    el: list[Elems] = _prefer_nt_images(rich.content)
    msg_chain: list[Element] = []
    ignore_next = False
    skip_common_image = False
    for raw in el:
        if not raw or raw == Elems():
            continue
        elif raw.elem_flags2 or raw.extra_info:
            # unused flags
            continue
        elif ignore_next:
            ignore_next = False
            continue
        if skip_common_image:
            skip_common_image = False
            if raw.common_elem and raw.common_elem.service_type == 48 and raw.common_elem.bus_type in (10, 20):
                continue
        if raw.text:  # msg
            msg = raw.text
            if msg.string and not msg.attr6_buf:  # Text
                msg_chain.append(elems.Text(text=msg.string))
            elif msg.attr6_buf:  # At
                buf3 = msg.attr6_buf
                if buf3[6]:  # AtAll
                    msg_chain.append(elems.AtAll(text=msg.string))
                else:  # At
                    msg_chain.append(
                        elems.At(
                            text=msg.string,
                            uin=int.from_bytes(buf3[7:11], "big"),
                            uid=str(msg.pb_reserved.get(9)) if msg.pb_reserved else "",
                        )
                    )
            else:
                raise AssertionError("Invalid message")
        elif raw.general_flags:
            gf = raw.general_flags
            reserve = gf.PbReserve
            if reserve:
                grey = reserve.grey
                if grey:
                    content = json.loads(grey.body.content)
                    msg_chain.append(elems.GreyTips(text=content["gray_tip"]))
        elif raw.face:  # q emoji
            emo = raw.face
            msg_chain.append(elems.Emoji(id=emo.index))
        elif raw.market_face:
            mf = raw.market_face
            msg_chain.append(
                elems.MarketFace(
                    name=mf.name,
                    face_id=mf.face_id,
                    tab_id=mf.tab_id,
                    width=mf.width,
                    height=mf.height,
                )
            )
            ignore_next = True
        elif raw.custom_face:  # gpic
            img = raw.custom_face
            skip_common_image = True
            msg_chain.append(
                elems.Image(
                    name=img.file_path,
                    size=img.size,
                    id=img.fileid,
                    md5=img.md5,
                    display_name=img.args.display_name,
                    width=img.width,
                    height=img.height,
                    url="https://gchat.qpic.cn" + (img.original_url or ""),
                    is_emoji=img.args.is_emoji or img.biz_type == 1,
                    qmsg=None,
                )
            )
        elif raw.not_online_image:
            img = raw.not_online_image
            skip_common_image = True
            msg_chain.append(
                elems.Image(
                    name=img.file_path,
                    size=img.file_len,
                    id=int(img.download_path.split("-")[1]),
                    md5=img.file_md5,
                    display_name=img.args.display_name,
                    width=img.width,
                    height=img.height,
                    url="https://gchat.qpic.cn" + (img.origin_path or ""),
                    is_emoji=img.args.is_emoji or img.biz_type == 1,
                    qmsg=None,
                )
            )
        elif raw.common_elem:
            common = raw.common_elem
            if common.service_type == 2:
                msg_chain.append(
                    elems.Poke(
                        # text=f"[poke:{common.pb_elem[1]}]",
                        id=common.pb_elem[1],
                        f7=common.pb_elem[7],
                        f8=common.pb_elem[8],
                    )
                )
            if common.service_type == 33:
                pb_elem = common.pb_elem or {}
                face_id = pb_elem.get(1)
                if isinstance(face_id, int) and face_id > 0:
                    msg_chain.append(elems.Emoji(id=face_id))
            if common.service_type == 37:
                pb_elem = common.pb_elem or {}
                face_id = pb_elem.get(3)
                if isinstance(face_id, int) and face_id > 0:
                    msg_chain.append(elems.Emoji(id=face_id))
            if common.service_type == 45:
                md_c: bytes = common.pb_elem[1]
                msg_chain.append(elems.Markdown(content=md_c.decode()))
            if common.service_type == 46:
                kb = PBKeyboard.decode(proto_encode(common.pb_elem)).keyboard
                msg_chain.append(
                    elems.Keyboard(
                        content=cast(list[elems.InlineKeyboard] | None, kb.content),
                        bot_appid=kb.bot_appid,
                    )
                )
            if common.service_type == 48 and common.bus_type in (11, 21):
                extra = MsgInfo.decode(proto_encode(common.pb_elem))
                index = extra.body[0].index
                info = _file_info_from_index(index)
                if common.bus_type == 21:
                    rsp_grp = pkg.response_head.rsp_grp
                    if rsp_grp is None:
                        raise ValueError("group response info is missing")
                    url = await client.fetch_video_url(index, gid=rsp_grp.gid)
                else:
                    url = await client.fetch_video_url(index, uid=client.uid)
                msg_chain.append(
                    elems.Video(
                        name=info.name,
                        size=info.size,
                        id=0,
                        md5=bytes.fromhex(info.hash),
                        width=info.width,
                        height=info.height,
                        time=info.time,
                        file_key=index.file_uuid,
                        url=url,
                        qmsg=None,
                    )
                )
            if common.bus_type in [10, 20]:  # 10: friend, 20: group
                extra = MsgInfo.decode(proto_encode(raw.common_elem.pb_elem))
                index = extra.body[0].index
                info = _file_info_from_index(index)
                uid = client.uid
                if common.bus_type == 20:
                    rsp_grp = pkg.response_head.rsp_grp
                    if rsp_grp is None:
                        raise ValueError("group response info is missing")
                    gid = rsp_grp.gid
                else:
                    gid = 0
                url = await client.fetch_image_url(
                    bus_type=cast(Literal[10, 20], common.bus_type),
                    node=index,
                    uid=uid,
                    gid=gid,
                )
                pic = extra.biz_info.pic
                msg_chain.append(
                    elems.Image(
                        name=info.name,
                        size=info.size,
                        id=0,
                        md5=bytes.fromhex(info.hash),
                        display_name=pic.summary if pic and pic.summary else "[图片]",
                        width=info.width,
                        height=info.height,
                        url=url,
                        is_emoji=bool(pic and (pic.biz_type or 0) == 1),
                        qmsg=None,
                        msg_info=extra,
                        bus_type=common.bus_type,
                    )
                )
        elif raw.trans_elem:
            elem_type, trans = raw.trans_elem.elem_type, raw.trans_elem.elem_value
            if elem_type == 24:
                reader = Reader(trans)
                reader.read_bytes(1)
                data = reader.read_bytes_with_length("u16", False)
                file_extra = GroupFileExtra.decode(data)
                f = elems.File.grp_paste_build(
                    file_size=file_extra.inner.info.file_size,
                    file_name=file_extra.inner.info.file_name,
                    file_md5=file_extra.inner.info.file_md5,
                    file_id=file_extra.inner.info.file_id,
                )
                if grp_id is None:
                    raise ValueError("group id is missing")
                f.file_url = await client.fetch_grp_file_url(grp_id, file_extra.inner.info.file_id)
                msg_chain.append(f)
        elif raw.rich_msg:
            service = raw.rich_msg
            if service.template:
                jr = service.template
                sid = service.service_id
                if jr[0]:
                    content = zlib.decompress(jr[1:])
                else:
                    content = jr[1:]
                if sid == 35:
                    # msg_chain.append(elems.MultiMsg(res_id=service))
                    root: minidom.Document = minidom.parseString(content)
                    msg_elem: minidom.Element = root.getElementsByTagName("msg")[0]
                    file_name = msg_elem.getAttribute("m_fileName")
                    multi_msg = elems.MulitMsg(
                        messages=[],
                        resid=msg_elem.getAttribute("m_resid") or None,
                        file_name=file_name,
                    )
                    await _attach_nested_forward(client, multi_msg, forward_context)
                    return [multi_msg]
                else:
                    msg_chain.append(elems.Service(id=sid, raw=content))
            ignore_next = True
        elif raw.open_data:
            msg_chain.append(elems.Raw(data=raw.open_data.data))
        elif raw.src_msg:  # msg source info
            src = raw.src_msg
            msg_text = ""

            for v in src.elems:
                if v and v.arg is not None:
                    msg_text += v.arg.text.decode(errors="replace")
            # src[10]: optional[grp_id]
            msg_chain.append(
                elems.Quote(
                    seq=src.seq,
                    uin=src.uin,
                    timestamp=src.timestamp,
                    uid=src.pb_reserved.uid or "" if src.pb_reserved else "",
                    msg=msg_text,
                )
            )
            ignore_next = True
        elif raw.mini_app:  # qq mini app or others
            service = raw.mini_app.template

            if service[0]:
                content = zlib.decompress(service[1:])
            else:
                content = service[1:]

            if multi_msg := _parse_multimsg_json(content):
                await _attach_nested_forward(client, multi_msg, forward_context)
                msg_chain.append(multi_msg)
            else:
                msg_chain.append(elems.Json(raw=content))
            ignore_next = True
        # elif 53 in raw:  # q emoji
        #     qe = raw[53]
        #     typ = qe[1]
        #     if typ == 33:  # sm size
        #         eid = qe[2][1]
        #         text = qe[2].get(2, f"[se:{eid}]")
        #     elif typ == 37:  # bg size
        #         eid = qe[2][3]
        #         text = qe[2][7]
        #     elif typ == 48:
        #         voice = unpack_dict(qe, "2.1.1.1")
        #     else:
        #         raise AttributeError("unknown type of reaction: ", qe)
        #
        #     msg_chain.append({
        #         "type": "reaction",
        #         "text": text,
        #         "show_type": typ,
        #         "id": eid
        #     })
        elif raw.video_file:
            video = raw.video_file

            msg_chain.append(
                elems.Video(
                    id=0,
                    time=video.length,
                    name=video.name,
                    size=video.size,
                    file_key=video.id,
                    md5=video.video_md5,
                    width=video.width,
                    height=video.height,
                    qmsg=None,
                    url="",  # TODO: fetch video url
                )
            )
        else:
            pass
            # print("unknown msg", raw)
    return msg_chain


async def parse_friend_msg(client: "Client", pkg: MsgPushBody) -> FriendMessage:
    from_uin, from_uid, to_uin, to_uid = parse_friend_info(pkg)

    seq = pkg.content_head.c2c_seq or 0
    client_seq = pkg.content_head.seq
    msg_id = pkg.content_head.random
    timestamp = pkg.content_head.timestamp
    parsed_msg = await parse_msg_new(client, pkg, fri_id=from_uid, grp_id=None)
    msg_text = "".join([getattr(msg, "display", "") for msg in parsed_msg])

    return FriendMessage(
        from_uin=from_uin,
        from_uid=from_uid,
        to_uin=to_uin,
        to_uid=to_uid,
        seq=seq,
        client_seq=client_seq,
        rand=msg_id,
        timestamp=timestamp,
        msg=msg_text,
        msg_chain=list(parsed_msg),
    )


async def parse_grp_msg(client: "Client", pkg: MsgPushBody) -> GroupMessage:
    user_id, uid, seq, time, rand = parse_msg_info(pkg)

    rsp_grp = pkg.response_head.rsp_grp
    if rsp_grp is None:
        raise ValueError("group response info is missing")
    grp_id = rsp_grp.gid
    grp_name = rsp_grp.grp_name or ""
    sub_id = pkg.response_head.sigmap or 0  # some client may not report it, old pcqq?
    sender_name = rsp_grp.sender_name
    sender_type = pkg.response_head.type or 0

    if isinstance(grp_name, bytes):  # unexpected end of data
        grp_name = grp_name.decode("utf-8", errors="ignore")

    parsed_msg = await parse_msg_new(client, pkg, fri_id=None, grp_id=grp_id)
    msg_text = "".join([getattr(msg, "display", "") for msg in parsed_msg])

    return GroupMessage(
        uin=user_id,
        uid=uid,
        nickname=sender_name,
        seq=seq,
        time=time,
        rand=rand,
        grp_id=grp_id,
        grp_name=grp_name,
        sub_id=sub_id,
        sender_type=sender_type,
        msg=msg_text,
        msg_chain=list(parsed_msg),
    )
