import struct
import zlib
from dataclasses import dataclass, field
from io import BytesIO

from lagrange.utils.crypto.ecdh import ecdh
from lagrange.utils.crypto.tea import qqtea_decrypt

_U32 = struct.Struct(">I")
_FRAME_HEAD = struct.Struct("!I2i")
_ZERO_KEY_16 = bytes(16)


@dataclass
class SSOPacket:
    seq: int
    ret_code: int
    extra: str
    session_id: bytes
    cmd: str = field(default="")
    data: bytes = field(default=b"")


def parse_lv(buffer: BytesIO):  # u32 len only
    length = struct.unpack(">I", buffer.read(4))[0]
    return buffer.read(length - 4)


def _decrypt_required(data: bytes, key: bytes, context: str) -> bytes:
    try:
        decrypted = qqtea_decrypt(data, key)
    except (ValueError, struct.error) as exc:
        raise ValueError(f"Failed to decrypt {context}") from exc
    if decrypted is None:
        raise ValueError(f"Failed to decrypt {context}")
    return decrypted


def parse_sso_header(raw: bytes, d2_key: bytes) -> tuple[int, str, bytes]:
    flag = raw[4]
    uin_length = _U32.unpack_from(raw, 6)[0]
    uin_end = 10 + uin_length - 4
    uin = raw[10:uin_end].decode()
    payload = raw[uin_end:]

    if flag == 0:  # no encrypted
        dec = payload
    elif flag == 1:  # enc with d2key
        dec = _decrypt_required(payload, d2_key, "SSO body with d2 key")
    elif flag == 2:  # enc with \x00*16
        dec = _decrypt_required(payload, _ZERO_KEY_16, "SSO body with zero key")
    else:
        raise TypeError(f"invalid encrypt flag: {flag}")
    return flag, uin, dec


def parse_sso_frame(buffer: bytes, is_oicq_body=False) -> SSOPacket:
    _, seq, ret_code = _FRAME_HEAD.unpack_from(buffer)
    pos = _FRAME_HEAD.size
    extra_length = _U32.unpack_from(buffer, pos)[0]
    pos += 4
    extra = buffer[pos : pos + extra_length - 4].decode("utf-8")
    pos += extra_length - 4
    cmd_length = _U32.unpack_from(buffer, pos)[0]
    pos += 4
    cmd = buffer[pos : pos + cmd_length - 4].decode("utf-8")
    pos += cmd_length - 4
    session_length = _U32.unpack_from(buffer, pos)[0]
    pos += 4
    session_id = buffer[pos : pos + session_length - 4]
    pos += session_length - 4

    if ret_code != 0:
        return SSOPacket(seq=seq, ret_code=ret_code, session_id=session_id, extra=extra)

    compress_type = _U32.unpack_from(buffer, pos)[0]
    pos += 4
    reserved_length = _U32.unpack_from(buffer, pos)[0]
    pos += 4 + reserved_length
    data_length = _U32.unpack_from(buffer, pos)[0]
    pos += 4
    data = buffer[pos : pos + data_length]
    if data:
        if compress_type == 0:
            pass
        elif compress_type == 1:
            data = zlib.decompress(data)
        elif compress_type == 8:
            data = data[4:]
        else:
            raise TypeError(f"Unsupported compress type {compress_type}")

    if is_oicq_body and cmd.find("wtlogin") == 0:
        data = parse_oicq_body(data)

    return SSOPacket(
        seq=seq,
        ret_code=ret_code,
        session_id=session_id,
        extra=extra,
        cmd=cmd,
        data=data,
    )


def parse_oicq_body(buffer: bytes) -> bytes:
    flag, enc_type = struct.unpack("!B12xHx", buffer[:16])

    if flag != 2:
        raise ValueError(f"Invalid OICQ response flag. Expected 2, got {flag}.")

    body = buffer[16:-1]
    if enc_type == 0:
        return _decrypt_required(body, ecdh["secp192k1"].share_key, "OICQ body")
    else:
        raise ValueError(f"Unknown encrypt type: {enc_type}")
