import struct

from typing_extensions import Self
from typing import TypeAlias

from lagrange.utils.crypto.tea import qqtea_encrypt

BYTES_LIKE: TypeAlias = bytes | bytearray | memoryview

_U8 = struct.Struct(">B")
_U16 = struct.Struct(">H")
_U32 = struct.Struct(">I")
_U64 = struct.Struct(">Q")
_I8 = struct.Struct(">b")
_I16 = struct.Struct(">h")
_I32 = struct.Struct(">i")
_I64 = struct.Struct(">q")
_F32 = struct.Struct(">f")
_F64 = struct.Struct(">d")
_BOOL = struct.Struct(">?")
_HH = struct.Struct(">HH")


class Builder:
    def __init__(self, encrypt_key: bytes | None = None):
        self._buffer = bytearray()
        self._encrypt_key = encrypt_key

    def __iadd__(self, other: BYTES_LIKE) -> Self:
        if isinstance(other, (bytes, bytearray, memoryview)):
            self._buffer += other
        else:
            raise TypeError(f"buffer must be bytes or bytearray, not {type(other)}")
        return self

    def __len__(self) -> int:
        return len(self._buffer)

    @property
    def buffer(self) -> bytearray:
        return self._buffer

    @property
    def data(self) -> bytes:
        if self._encrypt_key:
            return qqtea_encrypt(bytes(self._buffer), self._encrypt_key)
        return bytes(self.buffer)

    def _pack(self, struct_fmt: str, *args: object) -> Self:
        self._buffer += struct.pack(f">{struct_fmt}", *args)
        return self

    def pack(self, typ: int | None = None) -> bytes:
        data = self.data
        if typ is not None:
            return _HH.pack(typ, len(data)) + data
        return data

    def write_bool(self, v: bool) -> Self:
        self._buffer += _BOOL.pack(v)
        return self

    def write_byte(self, v: int) -> Self:
        self._buffer += _I8.pack(v)
        return self

    def write_bytes(self, v: BYTES_LIKE, *, with_length: bool = False) -> Self:
        if with_length:
            self.write_u16(len(v))
        self._buffer += v
        return self

    def write_string(self, s: str) -> Self:
        return self.write_bytes(s.encode(), with_length=True)

    def write_struct(self, struct_fmt: str, *args: object) -> Self:
        return self._pack(struct_fmt, *args)

    def write_u8(self, v: int) -> Self:
        if 0 <= v < 256:
            self._buffer.append(v)
        else:
            self._buffer += _U8.pack(v)
        return self

    def write_u16(self, v: int) -> Self:
        self._buffer += _U16.pack(v)
        return self

    def write_u32(self, v: int) -> Self:
        self._buffer += _U32.pack(v)
        return self

    def write_u64(self, v: int) -> Self:
        self._buffer += _U64.pack(v)
        return self

    def write_i8(self, v: int) -> Self:
        self._buffer += _I8.pack(v)
        return self

    def write_i16(self, v: int) -> Self:
        self._buffer += _I16.pack(v)
        return self

    def write_i32(self, v: int) -> Self:
        self._buffer += _I32.pack(v)
        return self

    def write_i64(self, v: int) -> Self:
        self._buffer += _I64.pack(v)
        return self

    def write_float(self, v: float) -> Self:
        self._buffer += _F32.pack(v)
        return self

    def write_double(self, v: float) -> Self:
        self._buffer += _F64.pack(v)
        return self

    def write_tlv(self, *tlvs: bytes) -> Self:
        self.write_u16(len(tlvs))
        for v in tlvs:
            self.write_bytes(v)
        return self
