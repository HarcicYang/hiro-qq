import struct
from functools import lru_cache

__all__ = ["qqtea_decrypt", "qqtea_encrypt"]

_MASK = 0xFFFFFFFF
_DELTA = 0x9E3779B9
_KEY = struct.Struct(">LLLL")
_BLOCK = struct.Struct(">LL")


class _TEA:
    """
    QQ TEA 加解密, 64比特明码, 128比特密钥
    这是一个确认线程安全的独立加密模块,使用时必须要有一个全局变量secret_key,要求大于等于16位
    """

    def __init__(self, secret_key: bytes):
        self.secret_key = secret_key
        self._key = _KEY.unpack_from(secret_key)

    @staticmethod
    def _preprocess(data: bytes) -> bytes:
        data_len = len(data)
        filln = (8 - (data_len + 2)) % 8 + 2
        return bytes([(filln - 2) | 0xF8]) + b"\xdc" * filln + data + b"\x00" * 7

    def _encrypt_block(self, v0: int, v1: int) -> tuple[int, int]:
        k0, k1, k2, k3 = self._key
        sum_ = _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        sum_ += _DELTA
        v0 = (v0 + ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        v1 = (v1 + ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        return v0, v1

    def _decrypt_block(self, v0: int, v1: int) -> tuple[int, int]:
        k0, k1, k2, k3 = self._key
        sum_ = 0xE3779B90
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x454021D7
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0xA708A81E
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x08D12E65
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x6A99B4AC
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0xCC623AF3
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x2E2AC13A
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x8FF34781
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0xF1BBCDC8
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x5384540F
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0xB54CDA56
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x1715609D
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x78DDE6E4
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0xDAA66D2B
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x3C6EF372
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        sum_ = 0x9E3779B9
        v1 = (v1 - ((((v0 << 4) & _MASK) + k2) ^ (v0 + sum_) ^ (((v0 >> 5) & _MASK) + k3))) & _MASK
        v0 = (v0 - ((((v1 << 4) & _MASK) + k0) ^ (v1 + sum_) ^ (((v1 >> 5) & _MASK) + k1))) & _MASK
        return v0, v1

    def encrypt(self, data: bytes) -> bytes:
        data = self._preprocess(data)
        result = bytearray(len(data))
        tr0 = tr1 = to0 = to1 = 0
        for offset in range(0, len(data), 8):
            plain0, plain1 = _BLOCK.unpack_from(data, offset)
            out0 = plain0 ^ tr0
            out1 = plain1 ^ tr1
            enc0, enc1 = self._encrypt_block(out0, out1)
            tr0, tr1 = enc0 ^ to0, enc1 ^ to1
            to0, to1 = out0, out1
            _BLOCK.pack_into(result, offset, tr0, tr1)
        return bytes(result)

    def decrypt(self, text: bytes) -> bytes | None:
        data_len = len(text)
        plain0, plain1 = self._decrypt_block(*_BLOCK.unpack_from(text))
        first_plain = _BLOCK.pack(plain0, plain1)
        pos = (first_plain[0] & 7) + 2
        result = bytearray(data_len)
        _BLOCK.pack_into(result, 0, plain0, plain1)
        precrypt0, precrypt1 = _BLOCK.unpack_from(text)
        for offset in range(8, data_len, 8):
            cipher0, cipher1 = _BLOCK.unpack_from(text, offset)
            current0, current1 = self._decrypt_block(cipher0 ^ plain0, cipher1 ^ plain1)
            _BLOCK.pack_into(result, offset, current0 ^ precrypt0, current1 ^ precrypt1)
            plain0, plain1 = current0, current1
            precrypt0, precrypt1 = cipher0, cipher1
        if result[-7:] != b"\x00" * 7:
            return None
        return bytes(result[pos + 1 : -7])


@lru_cache(maxsize=8)
def _get_tea(key: bytes) -> _TEA:
    return _TEA(key)


def qqtea_encrypt(data: bytes, key: bytes) -> bytes:
    return _get_tea(key).encrypt(data)


def qqtea_decrypt(data: bytes, key: bytes) -> bytes | None:
    return _get_tea(key).decrypt(data)


try:
    from ftea import TEA as FTEA  # type: ignore[missing-import]

    @lru_cache(maxsize=8)
    def _get_ftea(key: bytes) -> FTEA:
        return FTEA(key)

    def qqtea_encrypt(data: bytes, key: bytes) -> bytes:
        return _get_ftea(key).encrypt_qq(data)

    def qqtea_decrypt(data: bytes, key: bytes) -> bytes | None:
        return _get_ftea(key).decrypt_qq(data)

except ImportError:
    # Leave the pure Python version in place.
    pass
