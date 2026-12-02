import asyncio
import time
from functools import partial
from hashlib import md5, sha1
from typing import Any, BinaryIO
from collections.abc import Awaitable


def calc_file_hash_and_length(*files: BinaryIO, bs=262144) -> tuple[bytes, bytes, int]:
    fm, fs, length = md5(), sha1(), 0
    for f in files:
        try:
            buffer = bytearray(bs)
            readinto = getattr(f, "readinto", None)
            if readinto is not None:
                while True:
                    size = readinto(buffer)
                    if size is None:
                        block = f.read(bs)
                        fm.update(block)
                        fs.update(block)
                        length += len(block)
                        if len(block) != bs:
                            break
                    else:
                        if size:
                            block_view = memoryview(buffer)[:size]
                            fm.update(block_view)
                            fs.update(block_view)
                            length += size
                        if size != bs:
                            break
            else:
                while True:
                    block = f.read(bs)
                    fm.update(block)
                    fs.update(block)
                    length += len(block)
                    if len(block) != bs:
                        break
        finally:
            f.seek(0)
    return fm.digest(), fs.digest(), length


async def async_calc_file_hash_and_length(*files: BinaryIO, bs=262144) -> tuple[bytes, bytes, int]:
    return await asyncio.to_thread(partial(calc_file_hash_and_length, *files, bs=bs))


def itoa(i: int) -> str:  # int to address(str)
    signed = False
    if i < 0:
        signed = True
    return ".".join([str(p) for p in i.to_bytes(4, "big", signed=signed)])


async def timeit(func: Awaitable) -> tuple[float, Any]:
    start = time.time()
    result = await func
    return time.time() - start, result
