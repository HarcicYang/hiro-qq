import asyncio
from hashlib import sha1

from rehashes import PySha1  # type: ignore

from lagrange.pb.highway.flash_transfer import (
    FlashTransferSha1State,
    FlashTransferUploadBody,
    FlashTransferUploadReq,
    FlashTransferUploadResp,
)
from lagrange.utils.httpcat import HttpCat

BLOCK_SIZE = 1024 * 1024


class FlashTransferContext:
    def __init__(self, logger):
        self._logger = logger

    @staticmethod
    def _sha1_state(file, size: int) -> list[bytes]:
        digest = PySha1()
        states: list[bytes] = []
        remaining = size
        file.seek(0)
        while remaining:
            block = file.read(min(BLOCK_SIZE, remaining))
            if not block:
                raise ValueError("unexpected end of file")
            digest.update(block)
            remaining -= len(block)
            if remaining:
                # The serialized SHA-1 state starts with the five little-endian words.
                states.append(digest.serialize()[:20])
            else:
                states.append(bytes.fromhex(digest.finalize()))
        file.seek(0)
        return states

    async def upload(self, file, size: int, ukey: str, app_id: int) -> None:
        try:
            states = await asyncio.to_thread(self._sha1_state, file, size)
            offset = 0
            async with HttpCat(
                "multimedia.qfile.qq.com",
                443,
                ssl=True,
                headers={
                    "Accept": "*/*",
                    "Accept-Encoding": "gzip",
                    "Content-Type": "application/octet-stream",
                },
            ) as session:
                while offset < size:
                    block = file.read(min(BLOCK_SIZE, size - offset))
                    if not block:
                        raise ValueError("unexpected end of file")
                    request = FlashTransferUploadReq(
                        app_id=app_id,
                        field3=2,
                        body=FlashTransferUploadBody(
                            ukey=ukey,
                            start=offset,
                            end=offset + len(block) - 1,
                            sha1=sha1(block).digest(),
                            sha1_state=FlashTransferSha1State(state=states),
                            body=block,
                        ),
                    ).encode()
                    response = await session.send_request(
                        "POST",
                        "/sliceupload",
                        body=request,
                    )
                    if not 200 <= response.code < 300:
                        raise ConnectionError(response.code, response.body)
                    result = FlashTransferUploadResp.decode(response.decompressed_body)
                    if result.status != "success":
                        raise ConnectionError(result.status)
                    offset += len(block)
                    if self._logger.is_debug:
                        self._logger.debug(f"FlashTransfer upload: {offset * 100 // size}%")
        finally:
            file.seek(0)
