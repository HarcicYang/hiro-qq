from lagrange.utils.binary.protobuf import proto_field, ProtoStruct


class FlashTransferSha1State(ProtoStruct):
    state: list[bytes] = proto_field(1, default_factory=list)


class FlashTransferUploadBody(ProtoStruct):
    field1: bytes = proto_field(1, default=b"")
    ukey: str = proto_field(2)
    start: int = proto_field(3)
    end: int = proto_field(4)
    sha1: bytes = proto_field(5)
    sha1_state: FlashTransferSha1State = proto_field(6)
    body: bytes = proto_field(7)


class FlashTransferUploadReq(ProtoStruct):
    field1: int = proto_field(1, default=0)
    app_id: int = proto_field(2)
    field3: int = proto_field(3)
    body: FlashTransferUploadBody = proto_field(107)


class FlashTransferUploadResp(ProtoStruct):
    status: str = proto_field(5)
