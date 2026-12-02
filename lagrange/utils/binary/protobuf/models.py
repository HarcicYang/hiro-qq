import inspect
import sys
import types
import warnings
from collections.abc import Callable, Mapping
from dataclasses import MISSING
from types import GenericAlias
from typing import (
    Any,
    ClassVar,
    ForwardRef,
    TypeAlias,
    TypeVar,
    Union,
    get_args,
    get_origin,
    overload,
)

from typing_extensions import Self, dataclass_transform

from .coder import Proto, ProtoBuilder, proto_decode, proto_encode
from .util import eval_type

_ProtoTypes = Union[str, list, dict, bytes, int, float, bool, "ProtoStruct"]

T = TypeVar("T", bound=_ProtoTypes)
V = TypeVar("V")
NT: TypeAlias = dict[int, Union[_ProtoTypes, "NT"]]
NoneType = type(None)

KIND_OTHER = 0
KIND_INT = 1
KIND_STR = 2
KIND_BYTES = 3
KIND_BOOL = 4
KIND_FLOAT = 5
KIND_DICT = 6
KIND_LIST = 7
KIND_PROTOSTRUCT = 8
KIND_ANY = 9


def _get_all_args(tp):
    if args := get_args(tp):
        for arg in args:
            yield from _get_all_args(arg)
        yield from args


def _without_optional(typ: Any) -> Any:
    if get_origin(typ) in (Union, types.UnionType):
        args = [arg for arg in get_args(typ) if arg is not NoneType]
        if len(args) == 1:
            return args[0]
    return typ


def _classify_type(typ: Any, *, unwrap_optional: bool = True) -> tuple[int, Any, int, Any, int | None]:
    if unwrap_optional:
        typ = _without_optional(typ)
    if typ is Any:
        return KIND_ANY, Any, KIND_OTHER, Any, None

    origin = get_origin(typ)
    if origin is list:
        args = get_args(typ)
        elem_type = args[0] if args else Any
        elem_kind, _, _, _, _ = _classify_type(elem_type, unwrap_optional=False)
        return KIND_LIST, typ, elem_kind, elem_type, 2
    if origin is dict:
        return KIND_DICT, typ, KIND_OTHER, Any, 2
    if typ is int:
        return KIND_INT, typ, KIND_OTHER, Any, 0
    if typ is str:
        return KIND_STR, typ, KIND_OTHER, Any, 2
    if typ is bytes:
        return KIND_BYTES, typ, KIND_OTHER, Any, 2
    if typ is bool:
        return KIND_BOOL, typ, KIND_OTHER, Any, 0
    if typ is float:
        return KIND_FLOAT, typ, KIND_OTHER, Any, 1
    if typ is dict:
        return KIND_DICT, typ, KIND_OTHER, Any, 2
    if typ is list:
        return KIND_LIST, typ, KIND_ANY, Any, 2
    if isinstance(typ, type) and issubclass(typ, ProtoStruct):
        return KIND_PROTOSTRUCT, typ, KIND_OTHER, Any, 2
    return KIND_OTHER, typ, KIND_OTHER, Any, None


class ProtoField:
    name: str
    type: Any

    def __init__(self, tag: int, default: Any, default_factory: Any):
        if tag <= 0:
            raise ValueError("Tag must be a positive integer")
        self.tag = tag
        self.default = default
        self.default_factory = default_factory
        self._unevaluated = False
        self.name = ""
        self.type = Any
        self.kind = KIND_ANY
        self.base_type = Any
        self.elem_kind = KIND_OTHER
        self.elem_type = Any
        self.wire_type: int | None = None
        self._type_without_optional = Any

    def compile_type(self) -> None:
        self._type_without_optional = _without_optional(self.type)
        self.kind, self.base_type, self.elem_kind, self.elem_type, self.wire_type = _classify_type(self.type)

    def ensure_annotation(self, name: str, type_: Any) -> None:
        self.name = name
        self.type = type_
        if isinstance(type_, str):
            self._unevaluated = True
        elif (args := [*_get_all_args(type_)]) and any(isinstance(arg, str) for arg in args):
            self._unevaluated = True
        self.compile_type()

    def get_default(self) -> Any:
        if self.default is not MISSING:
            return self.default
        if self.default_factory is not MISSING:
            return self.default_factory()
        return MISSING

    @property
    def type_without_optional(self) -> Any:
        return self._type_without_optional


@overload  # `default` and `default_factory` are optional and mutually exclusive.
def proto_field(
    tag: int,
    *,
    default: T | None,
    init: bool = True,
    repr: bool = True,
    metadata: Mapping[Any, Any] | None = None,
    kw_only: bool = ...,
) -> T: ...


@overload
def proto_field(
    tag: int,
    *,
    default_factory: Callable[[], T],
    init: bool = True,
    repr: bool = True,
    metadata: Mapping[Any, Any] | None = None,
    kw_only: bool = ...,
) -> T: ...


@overload
def proto_field(
    tag: int,
    *,
    init: bool = True,
    repr: bool = True,
    metadata: Mapping[Any, Any] | None = None,
    kw_only: bool = ...,
) -> Any: ...


def proto_field(
    tag: int,
    *,
    default: Any | None = MISSING,
    default_factory: Any | None = MISSING,
    init: bool = True,
    repr: bool = True,
    metadata: Mapping[Any, Any] | None = None,
    kw_only: bool = False,
) -> "Any":
    return ProtoField(tag, default, default_factory)


def _decode_kind(kind: int, typ: Any, raw: Any) -> Any:
    if kind == KIND_INT:
        if isinstance(raw, int):
            return raw
    elif kind == KIND_STR:
        return raw.decode(errors="ignore")
    elif kind == KIND_BYTES:
        if isinstance(raw, bytes):
            return raw
    elif kind == KIND_BOOL:
        return raw == 1
    elif kind == KIND_DICT:
        return proto_decode(raw).proto
    elif kind == KIND_LIST:
        args = get_args(typ)
        if args:
            elem_type = args[0]
            elem_kind, _, _, _, _ = _classify_type(elem_type, unwrap_optional=False)
        else:
            elem_kind, elem_type = KIND_ANY, Any
        if isinstance(raw, list):
            return [_decode_kind(elem_kind, elem_type, value) for value in raw]
        return [_decode_kind(elem_kind, elem_type, raw)]
    elif kind == KIND_PROTOSTRUCT:
        return typ.decode(raw) if raw else None
    elif kind == KIND_ANY:
        return raw
    return _decode(typ, raw)


def _decode(typ: type[_ProtoTypes], raw):
    if isinstance(typ, str):
        raise ValueError(
            f"ForwardRef '{typ}' not resolved. "
            f"Please call ProtoStruct.update_forwardref({{'{typ}': {typ}}}) before decoding"
        )
    origin = get_origin(typ)
    if origin is list:
        real_typ = get_args(typ)[0]
        if isinstance(raw, list):
            return [_decode(real_typ, value) for value in raw]
        return [_decode(real_typ, raw)]
    if isinstance(typ, type) and issubclass(typ, ProtoStruct):
        return typ.decode(raw) if raw else None
    if typ is str:
        return raw.decode(errors="ignore")
    if typ is dict:
        return proto_decode(raw).proto
    if typ is bool:
        return raw == 1
    if typ is list:
        if not isinstance(raw, list):
            return [raw]
        return raw
    if isinstance(raw, typ):
        return raw
    raise NotImplementedError(f"unknown type '{typ}' and data {raw}")


def _decode_field_value(field: ProtoField, raw: Any) -> Any:
    if field.kind == KIND_LIST:
        if isinstance(raw, list):
            return [_decode_kind(field.elem_kind, field.elem_type, value) for value in raw]
        return [_decode_kind(field.elem_kind, field.elem_type, raw)]
    if field.kind in (KIND_OTHER, KIND_FLOAT):
        return _decode(field.type_without_optional, raw)
    return _decode_kind(field.kind, field.base_type, raw)


def check_type(value: Any, typ: Any) -> bool:
    if isinstance(typ, str):
        raise ValueError(
            f"ForwardRef '{typ}' not resolved. "
            f"Please call ProtoStruct.update_forwardref({{'{typ}': {typ}}}) before decoding"
        )
    if typ is Any:
        return True
    if typ is list:
        return isinstance(value, list)
    if typ is dict:
        return isinstance(value, dict)
    if isinstance(typ, GenericAlias):
        if get_origin(typ) is list:
            return all(check_type(item, get_args(typ)[0]) for item in value)
        if get_origin(typ) is dict:
            return all(
                check_type(key, get_args(typ)[0]) and check_type(item, get_args(typ)[1]) for key, item in value.items()
            )
        return False
    if get_origin(typ) is Union:  # Should Only be Optional
        return check_type(value, get_args(typ)[0]) if value is not None else True
    if isinstance(value, typ):
        return True
    return value is None  # proto3 std


_unevaluated_classes: set[type["ProtoStruct"]] = set()


@dataclass_transform(kw_only_default=True, field_specifiers=(proto_field,))
class ProtoStruct:
    __proto_fields__: ClassVar[dict[str, ProtoField]]
    __proto_debug__: ClassVar[bool]
    __proto_tag_map__: ClassVar[dict[int, ProtoField]]
    __proto_required__: ClassVar[tuple[ProtoField, ...]]
    __proto_defaults__: ClassVar[tuple[tuple[str, Any], ...]]
    __proto_default_factories__: ClassVar[tuple[tuple[str, Callable[[], Any]], ...]]
    __proto_encode_plan__: ClassVar[tuple[ProtoField, ...]]
    __proto_duplicate_tags__: ClassVar[tuple[int, ...]]

    def __init__(self, __from_raw: bool = False, /, **kwargs):
        undefined_params: list[ProtoField] = []
        for name, field in self.__proto_fields__.items():
            if name in kwargs:
                value = kwargs.pop(name)
                if __from_raw:
                    value = _decode_field_value(field, value)
                if not check_type(value, field.type):
                    raise TypeError(f"'{value}' is not a instance of type '{field.type}'")
                setattr(self, name, value)
            elif (default := field.get_default()) is not MISSING:
                setattr(self, name, default)
            else:
                undefined_params.append(field)
        if undefined_params:
            raise AttributeError(
                f"Missing required parameters: {', '.join(f'{field.name}({field.tag})' for field in undefined_params)}"
            )

    @classmethod
    def _compile_codec(cls) -> None:
        fields = cls.__proto_fields__
        tag_map: dict[int, ProtoField] = {}
        duplicate_tags: list[int] = []

        for field in fields.values():
            field.compile_type()
            previous = tag_map.get(field.tag)
            if previous is None:
                tag_map[field.tag] = field
            else:
                duplicate_tags.append(field.tag)

        cls.__proto_tag_map__ = tag_map
        cls.__proto_required__ = tuple(
            field for field in fields.values() if field.default is MISSING and field.default_factory is MISSING
        )
        cls.__proto_defaults__ = tuple(
            (field.name, field.default) for field in fields.values() if field.default is not MISSING
        )
        cls.__proto_default_factories__ = tuple(
            (field.name, field.default_factory)
            for field in fields.values()
            if field.default is MISSING and field.default_factory is not MISSING
        )
        cls.__proto_encode_plan__ = tuple(fields.values())
        cls.__proto_duplicate_tags__ = tuple(duplicate_tags)

    @classmethod
    def _process_field(cls):
        fields = {}

        for base in cls.__mro__[-1:0:-1]:
            base_fields = getattr(base, "__proto_fields__", None)
            if base_fields is not None:
                for field in base_fields.values():
                    fields[field.name] = field

        cls_annotations = inspect.get_annotations(cls, eval_str=False)
        cls_fields: list[ProtoField] = []
        for name, typ in cls_annotations.items():
            field = getattr(cls, name, MISSING)
            if field is MISSING:
                raise TypeError(f"{name!r} should define its proto_field!")
            field.ensure_annotation(name, typ)
            if field._unevaluated:
                _unevaluated_classes.add(cls)
            cls_fields.append(field)

        for field in cls_fields:
            fields[field.name] = field
            if field.default is MISSING:
                delattr(cls, field.name)

        for name, value in cls.__dict__.items():
            if isinstance(value, ProtoField) and name not in cls_annotations:
                raise TypeError(f"{name!r} is a proto_field but has no type annotation")

        cls.__proto_fields__ = fields
        cls._compile_codec()

    @classmethod
    def update_forwardref(cls, mapping: dict[str, "type[ProtoStruct]"]):
        """更新 ForwardRef"""
        for field in cls.__proto_fields__.values():
            if not field._unevaluated:
                continue
            try:
                typ = field.type
                if isinstance(typ, str):
                    typ = ForwardRef(typ, is_argument=False, is_class=True)
                field.type = eval_type(typ, mapping, mapping)  # type: ignore
                field._unevaluated = False
            except NameError:
                pass
        cls._compile_codec()

    def __init_subclass__(cls, **kwargs):
        cls.__proto_debug__ = kwargs.pop("debug") if "debug" in kwargs else False
        cls._process_field()
        super().__init_subclass__(**kwargs)

    def __repr__(self) -> str:
        attrs = ""
        for key, value in vars(self).items():
            if key.startswith("_"):
                continue
            attrs += f"{key}={value!r}, "
        return f"{self.__class__.__name__}({attrs[:-2]})"

    @staticmethod
    def _encode_nested_bytes(value: "ProtoStruct") -> bytes:
        builder = ProtoBuilder()
        value._encode_into(builder)
        return bytes(builder._buffer)

    @staticmethod
    def _encode_nested(builder: ProtoBuilder, value: "ProtoStruct") -> None:
        buf = builder._buffer
        length_pos = len(buf)
        buf.append(0)
        start = len(buf)
        value._encode_into(builder)
        length = len(buf) - start
        if length < 128:
            buf[length_pos] = length
            return
        encoded_length = bytearray()
        while length > 127:
            encoded_length.append((length & 127) | 128)
            length >>= 7
        encoded_length.append(length)
        buf[length_pos : length_pos + 1] = encoded_length

    @staticmethod
    def _encode_typed(builder: ProtoBuilder, tag: int, value: Any, kind: int) -> None:
        if value is None:
            return
        if kind == KIND_PROTOSTRUCT and isinstance(value, ProtoStruct):
            builder.write_varint(tag << 3 | 2)
            ProtoStruct._encode_nested(builder, value)
            return
        if kind == KIND_INT and isinstance(value, int):
            builder.write_varint(tag << 3)
            builder.write_varint(value if value >= 0 else value & 0xFFFFFFFF)
            return
        if kind == KIND_BOOL and isinstance(value, bool):
            builder.write_varint(tag << 3)
            builder.write_varint(1 if value else 0)
            return
        if kind == KIND_STR and isinstance(value, str):
            builder.write_varint(tag << 3 | 2)
            encoded = value.encode("utf-8")
            builder.write_varint(len(encoded))
            builder._buffer.extend(encoded)
            return
        if kind == KIND_BYTES and isinstance(value, bytes):
            builder.write_varint(tag << 3 | 2)
            builder.write_varint(len(value))
            builder._buffer.extend(value)
            return
        if kind == KIND_DICT and isinstance(value, dict):
            builder.write_varint(tag << 3 | 2)
            encoded = proto_encode(value)
            builder.write_varint(len(encoded))
            builder._buffer.extend(encoded)
            return
        ProtoStruct._encode_value(builder, tag, value)

    @staticmethod
    def _encode_value(builder: ProtoBuilder, tag: int, value: Any) -> None:
        if value is None:
            return
        if isinstance(value, ProtoStruct):
            wire_type = 2
        elif isinstance(value, bool):
            wire_type = 0
        elif isinstance(value, int):
            wire_type = 0
        elif isinstance(value, float):
            wire_type = 1
        elif isinstance(value, (str, bytes, bytearray, dict)):
            wire_type = 2
        else:
            raise Exception("Unsupported wire type in protobuf")

        builder.write_varint(tag << 3 | wire_type)
        if wire_type == 0:
            number = 1 if value is True else 0 if value is False else value
            builder.write_varint(number if number >= 0 else number & 0xFFFFFFFF)
        elif wire_type == 1:
            raise NotImplementedError
        elif isinstance(value, ProtoStruct):
            ProtoStruct._encode_nested(builder, value)
        elif isinstance(value, dict):
            encoded = proto_encode(value)
            builder.write_varint(len(encoded))
            builder._buffer.extend(encoded)
        elif isinstance(value, str):
            encoded = value.encode("utf-8")
            builder.write_varint(len(encoded))
            builder._buffer.extend(encoded)
        else:
            builder.write_varint(len(value))
            builder._buffer.extend(value)

    def _encode_into(self, builder: ProtoBuilder) -> None:
        if self.__proto_duplicate_tags__:
            raise ValueError(f"duplicate tag: {self.__proto_duplicate_tags__[0]}")
        instance_dict = self.__dict__
        encode_typed = self._encode_typed
        for field in self.__proto_encode_plan__:
            value = instance_dict[field.name]
            if isinstance(value, list):
                for item in value:
                    encode_typed(builder, field.tag, item, field.elem_kind)
            else:
                encode_typed(builder, field.tag, value, field.kind)

    def encode(self) -> bytes:
        builder = ProtoBuilder()
        self._encode_into(builder)
        return bytes(builder._buffer)

    @classmethod
    def decode(cls, data: bytes) -> Self:
        if not data:
            raise ValueError(f"Cannot decode empty protobuf for {cls.__name__}")
        if cls.__init__ is not ProtoStruct.__init__:
            pb_dict: Proto = proto_decode(data, 0).proto
            kwargs = {
                field.name: pb_dict.pop(field.tag) for field in cls.__proto_fields__.values() if field.tag in pb_dict
            }
            if pb_dict and cls.__proto_debug__:
                warnings.warn(f"unhandled tags '{pb_dict}' on {cls}", RuntimeWarning, stacklevel=2)
            return cls(True, **kwargs)

        instance = object.__new__(cls)
        instance_dict = instance.__dict__
        for name, default in cls.__proto_defaults__:
            instance_dict[name] = default
        for name, factory in cls.__proto_default_factories__:
            instance_dict[name] = factory()

        tag_map = cls.__proto_tag_map__
        debug = cls.__proto_debug__
        unknown: Proto = {}
        seen: set[str] = set()
        lists: dict[str, list[Any]] = {}
        buf = data
        pos = 0
        end = len(buf)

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
                raw = 0
                shift = 0
                while True:
                    byte = buf[pos]
                    pos += 1
                    raw |= (byte & 127) << shift
                    if byte < 128:
                        break
                    shift += 7
            elif wire_type == 1:
                raw = int.from_bytes(buf[pos : pos + 8], "big")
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
                raw = buf[start:pos]
                if len(raw) != length:
                    raise ValueError("length of data does not match")
            elif wire_type == 5:
                raw = int.from_bytes(buf[pos : pos + 4], "big")
                pos += 4
            else:
                raise AssertionError(wire_type)

            field = tag_map.get(tag)
            if field is None:
                if debug:
                    previous = unknown.get(tag)
                    if previous is None:
                        unknown[tag] = raw
                    elif isinstance(previous, list):
                        previous.append(raw)
                    else:
                        unknown[tag] = [previous, raw]
                continue

            name = field.name
            if field.kind == KIND_LIST:
                decoded = _decode_kind(field.elem_kind, field.elem_type, raw)
                current = lists.get(name)
                if current is None:
                    current = [decoded]
                    lists[name] = current
                    instance_dict[name] = current
                else:
                    current.append(decoded)
                seen.add(name)
            else:
                if name in seen:
                    raise NotImplementedError(f"repeated scalar field '{name}' is not supported")
                instance_dict[name] = _decode_field_value(field, raw)
                seen.add(name)

        if unknown and debug:
            warnings.warn(f"unhandled tags '{unknown}' on {cls}", RuntimeWarning, stacklevel=2)

        missing = [field for field in cls.__proto_required__ if field.name not in seen]
        if missing:
            raise AttributeError(
                f"Missing required parameters: {', '.join(f'{field.name}({field.tag})' for field in missing)}"
            )
        return instance

    def to_raw_dict(self) -> NT:
        if self.__proto_duplicate_tags__:
            raise ValueError(f"duplicate tag: {self.__proto_duplicate_tags__[0]}")
        result: NT = {}
        instance_dict = self.__dict__
        for field in self.__proto_encode_plan__:
            value = instance_dict[field.name]
            if value is None:
                continue
            if isinstance(value, list):
                encoded = [
                    ProtoStruct._encode_nested_bytes(item)
                    if isinstance(item, ProtoStruct)
                    else proto_encode(item)
                    if isinstance(item, dict)
                    else item
                    for item in value
                    if item is not None
                ]
                if encoded:
                    result[field.tag] = encoded  # type: ignore[assignment]
            elif isinstance(value, ProtoStruct):
                result[field.tag] = ProtoStruct._encode_nested_bytes(value)
            elif isinstance(value, dict):
                result[field.tag] = proto_encode(value)
            else:
                result[field.tag] = value
        return result


def evaluate_all():
    modules = set()
    for cls in _unevaluated_classes:
        modules.add(cls.__module__)
        for base in cls.__mro__[-1:0:-1][2:]:
            modules.add(base.__module__)
    globalns = {}
    for module in modules:
        globalns.update(getattr(sys.modules.get(module, None), "__dict__", {}))
    for cls in _unevaluated_classes:
        cls.update_forwardref(globalns)
    _unevaluated_classes.clear()
    modules.clear()
    globalns.clear()
