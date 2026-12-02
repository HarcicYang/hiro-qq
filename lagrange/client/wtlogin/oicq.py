import hashlib
import os
import struct
from functools import lru_cache

from lagrange.client.packet import PacketBuilder
from lagrange.info import AppInfo, DeviceInfo, SigInfo
from lagrange.utils.binary.protobuf import proto_decode, proto_encode
from lagrange.utils.binary.reader import Reader
from lagrange.utils.crypto.ecdh import ecdh
from lagrange.utils.crypto.tea import qqtea_decrypt, qqtea_encrypt
from lagrange.utils.log import log
from lagrange.utils.operator import timestamp

_U16 = struct.Struct(">H")
_U32 = struct.Struct(">I")
_SSO_UNKNOWN_BYTES = bytes.fromhex("020000000000000000000000")


@lru_cache(maxsize=128)
def _guid_bytes(guid: str) -> bytes:
    return bytes.fromhex(guid)


@lru_cache(maxsize=128)
def _uin_bytes(uin: int) -> bytes:
    return str(uin).encode()


@lru_cache(maxsize=128)
def _utf8(value: str) -> bytes:
    return value.encode()


def build_code2d_packet(uin: int, cmd_id: int, app_info: AppInfo, body: bytes) -> bytes:
    """need build_uni_packet function to wrapper"""
    return build_login_packet(
        uin,
        "wtlogin.trans_emp",
        app_info,
        (
            PacketBuilder()
            .write_u8(0)
            .write_u16(len(body) + 53)
            .write_u32(app_info.app_id)
            .write_u32(0x72)
            .write_bytes(bytes(3))
            .write_u32(timestamp())
            .write_u8(2)
            .write_u16(len(body) + 49)
            .write_u16(cmd_id)
            .write_bytes(bytes(21))
            .write_u8(3)
            .write_u32(50)
            .write_bytes(bytes(14))
            .write_u32(app_info.app_id)
            .write_bytes(body)
        ).pack(),
    )


def build_login_packet(uin: int, cmd: str, app_info: AppInfo, body: bytes) -> bytes:
    enc_body = qqtea_encrypt(body, ecdh["secp192k1"].share_key)

    frame_body = (
        PacketBuilder()
        .write_u16(8001)
        .write_u16(2064 if cmd == "wtlogin.login" else 2066)
        .write_u16(0)
        .write_u32(uin)
        .write_u8(3)
        .write_u8(135)
        .write_u32(0)
        .write_u8(19)
        .write_u16(0)
        .write_u16(app_info.app_client_version)
        .write_u32(0)
        .write_u8(1)
        .write_u8(1)
        .write_bytes(bytes(16))
        .write_u16(0x102)
        .write_u16(len(ecdh["secp192k1"].public_key))
        .write_bytes(ecdh["secp192k1"].public_key)
        .write_bytes(enc_body)
        .write_u8(3)
    ).pack()

    frame = (
        PacketBuilder()
        .write_u8(2)
        .write_u16(len(frame_body) + 3)  # + 2 + 1
        .write_bytes(frame_body)
    ).pack()

    return frame


def build_uni_packet(
    uin: int,
    seq: int,
    cmd: str,
    sign: dict,
    app_info: AppInfo,
    device_info: DeviceInfo,
    sig_info: SigInfo,
    body: bytes,
    msg_type: int | None = None,
) -> bytes:
    random_trace = os.urandom(24).hex()
    trace = f"00-{random_trace[:32]}-{random_trace[32:]}-01"

    head: dict = {15: trace, 16: sig_info.uid}
    if app_info.os.casefold() == "android":
        head[21] = 0 if msg_type == 0 else 32
        head[26] = 100
    if sign:
        head[24] = {
            1: bytes.fromhex(sign["sign"]),
            2: bytes.fromhex(sign["token"]),
            3: bytes.fromhex(sign["extra"]),
        }

    cmd_bytes = _utf8(cmd)
    version_bytes = _utf8(app_info.current_version)
    encoded_head = proto_encode(head)
    guid_bytes = _guid_bytes(device_info.guid)

    sso_packet = bytearray(4)
    sso_packet += _U32.pack(seq)
    sso_packet += _U32.pack(app_info.sub_app_id)
    sso_packet += _U32.pack(2052)  # locale id
    sso_packet += _SSO_UNKNOWN_BYTES
    sso_packet += _U32.pack(len(sig_info.tgt) + 4)
    sso_packet += sig_info.tgt
    sso_packet += _U32.pack(len(cmd_bytes) + 4)
    sso_packet += cmd_bytes
    sso_packet += _U32.pack(4)
    sso_packet += _U32.pack(len(guid_bytes) + 4)
    sso_packet += guid_bytes
    sso_packet += _U32.pack(4)
    sso_packet += _U16.pack(len(version_bytes) + 2)
    sso_packet += version_bytes
    sso_packet += _U32.pack(len(encoded_head) + 4)
    sso_packet += encoded_head
    sso_packet[:4] = _U32.pack(len(sso_packet))
    sso_packet += _U32.pack(len(body) + 4)
    sso_packet += body

    encrypted = qqtea_encrypt(bytes(sso_packet), sig_info.d2_key)
    uin_bytes = _uin_bytes(uin)

    service = bytearray()
    service += _U32.pack(12)
    service.append(1 if sig_info.d2 else 2)
    service += _U32.pack(len(sig_info.d2) + 4)
    service += sig_info.d2
    service.append(0)
    service += _U32.pack(len(uin_bytes) + 4)
    service += uin_bytes
    service += encrypted

    result = bytearray(_U32.pack(len(service) + 4))
    result += service
    return bytes(result)


def decode_login_response_state(buf: bytes, sig: SigInfo) -> tuple[int, dict[int, bytes]]:
    reader = Reader(buf)
    reader.read_bytes(2)
    typ = reader.read_u8()
    tlv = reader.read_tlv()

    if typ == 0:
        try:
            decrypted = qqtea_decrypt(tlv[0x119], sig.tgtgt)
        except (ValueError, struct.error) as exc:
            raise ValueError("Failed to decrypt login response") from exc
        if decrypted is None:
            raise ValueError("Failed to decrypt login response")
        reader = Reader(decrypted)
        tlv = reader.read_tlv()
        sig.tgt = tlv.get(0x10A) or sig.tgt
        sig.d2 = tlv.get(0x143) or sig.d2
        sig.d2_key = tlv.get(0x305) or sig.d2_key
        sig.tgtgt = hashlib.md5(sig.d2_key).digest()
        sig.temp_pwd = tlv[0x106]
        sig.uid = proto_decode(tlv[0x543]).into((9, 11, 1), bytes).decode()
        sig.info_updated()

        log.login.debug("SigInfo got")
        log.login.info(f"Login success, username: {tlv[0x11A][5:].decode()}")

    return typ, tlv


def decode_login_response(buf: bytes, sig: SigInfo):
    typ, tlv = decode_login_response_state(buf, sig)

    if typ == 0:
        return True
    elif 0x146 in tlv:
        err_buf = Reader(tlv[0x146])
        err_buf.read_bytes(4)
        title = err_buf.read_string(err_buf.read_u16())
        content = err_buf.read_string(err_buf.read_u16())
    elif 0x149 in tlv:
        err_buf = Reader(tlv[0x149])
        err_buf.read_bytes(2)
        title = err_buf.read_string(err_buf.read_u16())
        content = err_buf.read_string(err_buf.read_u16())
    else:
        title = "未知错误"
        content = "无法解析错误原因，请将完整日志提交给开发者"

    log.login.error(f"Login fail on oicq({hex(typ)}): [{title}]>{content}")

    return False
