import struct
from typing import Union, TypeVar
from collections.abc import Mapping, Sequence
from typing_extensions import Self
from typing import TypeAlias

from lagrange.utils.binary.builder import Builder
from lagrange.utils.binary.reader import Reader

Proto: TypeAlias = dict[int, "ProtoEncodable"]
ProtoInput: TypeAlias = Mapping[int, object]
LengthDelimited: TypeAlias = Union[str, "Proto", bytes]
ProtoEncodable: TypeAlias = (
    int | float | bool | LengthDelimited | Sequence["ProtoEncodable"] | Mapping[int, "ProtoEncodable"]
)
TProtoEncodable = TypeVar("TProtoEncodable", bound="ProtoEncodable")
_U32 = struct.Struct(">I")
_U64 = struct.Struct(">Q")


class ProtoDecoded:
    def __init__(self, proto: Proto):
        self.proto = proto

    def __getitem__(self, item: int) -> "ProtoEncodable":
        return self.proto[item]

    def into(self, field: int | tuple[int, ...], tp: type[TProtoEncodable]) -> TProtoEncodable:
        if isinstance(field, int):
            return self.proto[field]  # type: ignore
        else:
            data = self.proto
            for f in field:
                data = data[f]  # type: ignore
            return data  # type: ignore


class ProtoBuilder(Builder):
    def write_varint(self, v: int) -> Self:
        buf = self._buffer
        if 0 <= v < 128:
            buf.append(v)
            return self

        while v > 127:
            buf.append((v & 127) | 128)
            v >>= 7
        buf.append(v)
        return self

    def write_length_delimited(self, v: LengthDelimited) -> Self:
        if isinstance(v, dict):
            v = proto_encode(v)
        elif isinstance(v, str):
            v = v.encode("utf-8")

        self.write_varint(len(v)).write_bytes(v)
        return self


class ProtoReader(Reader):
    def read_varint(self) -> int:
        value = 0
        count = 0
        buf = self._buffer
        pos = self._pos

        while True:
            byte = buf[pos]
            pos += 1
            value |= (byte & 127) << (count * 7)
            count += 1

            if (byte & 128) <= 0:
                break

        self._pos = pos
        return value

    def read_length_delimited(self) -> bytes:
        length = self.read_varint()
        data = self.read_bytes(length)
        if len(data) != length:
            raise ValueError("length of data does not match")
        return data


def proto_decode(data: bytes, max_layer: int = -1) -> ProtoDecoded:
    buf = data
    pos = 0
    end = len(buf)
    proto: Proto = {}

    while pos < end:
        leaf = 0
        shift = 0
        while True:
            byte = buf[pos]
            pos += 1
            leaf |= (byte & 127) << shift
            if byte < 128:
                break
            shift += 7

        tag = leaf >> 3
        wire_type = leaf & 7

        assert tag > 0, f"Invalid tag: {tag}"

        if wire_type == 0:
            value = 0
            shift = 0
            while True:
                byte = buf[pos]
                pos += 1
                value |= (byte & 127) << shift
                if byte < 128:
                    break
                shift += 7
        elif wire_type == 1:
            value = _U64.unpack_from(buf, pos)[0]
            pos += 8
        elif wire_type == 2:
            length = 0
            shift = 0
            while True:
                byte = buf[pos]
                pos += 1
                length |= (byte & 127) << shift
                if byte < 128:
                    break
                shift += 7

            start = pos
            pos += length
            value = buf[start:pos]
            if len(value) != length:
                raise ValueError("length of data does not match")

            if max_layer != 0 and len(value) > 1:
                try:  # serialize nested
                    value = proto_decode(value, max_layer - 1).proto
                except Exception:
                    pass
        elif wire_type == 5:
            value = _U32.unpack_from(buf, pos)[0]
            pos += 4
        else:
            raise AssertionError(wire_type)

        if tag in proto:  # repeated elem
            previous = proto[tag]
            if isinstance(previous, list):
                previous.append(value)
            else:
                proto[tag] = [previous, value]
        else:
            proto[tag] = value

    return ProtoDecoded(proto)


def proto_encode(proto: ProtoInput) -> bytes:
    builder = ProtoBuilder()
    buf = builder._buffer

    for tag, value in proto.items():
        if isinstance(value, list):
            values = value
        else:
            values = (value,)

        for item in values:
            if item is None:
                continue

            if isinstance(item, bool):
                wire_type = 0
            elif isinstance(item, int):
                wire_type = 0
            elif isinstance(item, float):
                wire_type = 1
            elif isinstance(item, (str, bytes, bytearray, dict)):
                wire_type = 2
            else:
                raise Exception("Unsupported wire type in protobuf")

            builder.write_varint(tag << 3 | wire_type)
            if wire_type == 0:
                if not isinstance(item, int):
                    raise Exception("Unsupported wire type in protobuf")
                number = item
                builder.write_varint(number if number >= 0 else number & 0xFFFFFFFF)
            elif wire_type == 1:
                raise NotImplementedError
            elif isinstance(item, dict):
                encoded = proto_encode(item)
                builder.write_varint(len(encoded))
                buf.extend(encoded)
            elif isinstance(item, str):
                encoded = item.encode("utf-8")
                builder.write_varint(len(encoded))
                buf.extend(encoded)
            elif isinstance(item, (bytes, bytearray)):
                builder.write_varint(len(item))
                buf.extend(item)
            else:
                raise Exception("Unsupported wire type in protobuf")

    return bytes(buf)
