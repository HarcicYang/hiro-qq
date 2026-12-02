import struct
from typing import BinaryIO

from lagrange.pb.highway.head import HighwayTransRespHead

_FRAME_HEAD = struct.Struct("!BII")


def write_frame(head: bytes, body: bytes) -> bytes:
    head_size = len(head)
    body_size = len(body)
    buf = bytearray(10 + head_size + body_size)
    _FRAME_HEAD.pack_into(buf, 0, 0x28, head_size, body_size)
    buf[9 : 9 + head_size] = head
    buf[9 + head_size : 9 + head_size + body_size] = body
    buf[-1] = 0x29
    return bytes(buf)


def read_frame_bytes(data: bytes) -> tuple[HighwayTransRespHead, bytes]:
    if len(data) < 10:
        raise ValueError("Invalid frame head", data)
    marker, head_length, body_length = _FRAME_HEAD.unpack_from(data)
    if marker != 0x28 or len(data) < 10 + head_length + body_length:
        raise ValueError("Invalid frame head", data)
    head_start = 9
    body_start = head_start + head_length
    return (
        HighwayTransRespHead.decode(data[head_start:body_start]),
        data[body_start : body_start + body_length],
    )


def read_frame(
    reader: BinaryIO,
) -> tuple[HighwayTransRespHead, bytes]:
    head = reader.read(9)
    if len(head) != 9 or head[0] != 0x28:
        raise ValueError("Invalid frame head", head)
    hl, bl = _FRAME_HEAD.unpack_from(head)[1:]
    try:
        return (
            HighwayTransRespHead.decode(reader.read(hl)),
            reader.read(bl),
        )
    finally:
        reader.read(1)  # flush end byte
