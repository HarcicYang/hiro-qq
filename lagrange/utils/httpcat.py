import asyncio
import gzip
import json
import zlib
from dataclasses import dataclass
from typing import overload, Literal
from urllib import parse

from .log import log

_logger = log.fork("utils.httpcat")


@dataclass
class HttpResponse:
    code: int
    status: str
    header: dict[str, str]
    body: bytes
    cookies: dict[str, str]

    @property
    def decompressed_body(self) -> bytes:
        if "Content-Encoding" in self.header:
            if self.header["Content-Encoding"] == "gzip":
                return gzip.decompress(self.body)
            elif self.header["Content-Encoding"] == "deflate":
                return zlib.decompress(self.body)
            else:
                raise TypeError("Unsuppoted compress type:", self.header["Content-Encoding"])
        else:
            return self.body

    def json(self, verify_type=True):
        if "Content-Type" in self.header and self.header["Content-Type"].find("application/json") == -1 and verify_type:
            raise TypeError(self.header.get("Content-Type", "NotSet"))
        return json.loads(self.decompressed_body)

    def text(self, encoding="utf-8", errors="strict") -> str:
        return self.decompressed_body.decode(encoding, errors)


class HttpCat:
    def __init__(
        self,
        host: str,
        port: int,
        headers: dict[str, str] | None = None,
        cookies: dict[str, str] | None = None,
        ssl=False,
        timeout=5,
    ):
        self.host = host
        self.port = port
        self.ssl = ssl
        self.header: dict[str, str] = headers or {}
        self.cookie: dict[str, str] = cookies or {}
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._stop_flag = False
        self._timeout = timeout
        self._lock: asyncio.Lock | None = None
        self.header["Connection"] = "keep-alive"

    @classmethod
    def _encode_header(cls, method: str, path: str, header: dict[str, str], *, protocol="HTTP/1.1") -> bytes:
        lines = [f"{method.upper()} {path} {protocol}"]
        lines.extend(f"{key}: {value}" for key, value in header.items())
        return ("\r\n".join(lines) + "\r\n\r\n").encode()

    @staticmethod
    async def _read_line(reader: asyncio.StreamReader) -> str:
        return (await reader.readline()).rstrip(b"\r\n").decode()

    @staticmethod
    def _parse_url(url: str) -> tuple[tuple[str, int], str, bool]:
        purl = parse.urlparse(url)
        if purl.scheme not in ("http", "https"):
            raise ValueError("unsupported scheme:", purl.scheme)
        if purl.netloc.find(":") != -1:
            host, port = purl.netloc.split(":")
        else:
            host = purl.netloc
            if purl.scheme == "https":
                port = 443
            else:
                port = 80
        return (
            (host, int(port)),
            parse.quote(purl.path) + ("?" + purl.query if purl.query else ""),
            purl.scheme == "https",
        )

    @classmethod
    async def _read_all(cls, header: dict, reader: asyncio.StreamReader) -> bytes:
        if header.get("Transfer-Encoding") == "chunked":
            bs = bytearray()
            while True:
                len_hex = await cls._read_line(reader)
                if len_hex:
                    length = int(len_hex.split(";", 1)[0], 16)
                    if length:
                        bs += await reader.readexactly(length)
                        await cls._read_line(reader)  # CRLF that ends the chunk
                    else:
                        while await cls._read_line(reader):
                            pass
                        break
                else:
                    if header.get("Connection") == "close":  # cloudflare?
                        break
                    raise ConnectionResetError("Connection reset by peer")
            return bytes(bs)
        elif "Content-Length" in header:
            return await reader.readexactly(int(header["Content-Length"]))
        else:
            return await reader.read()

    @classmethod
    async def _parse_response(cls, reader: asyncio.StreamReader) -> HttpResponse:
        try:
            raw_head = await reader.readuntil(b"\r\n\r\n")
        except asyncio.IncompleteReadError as exc:
            raise ConnectionResetError("Connection reset before response header") from exc
        if not raw_head:
            raise ConnectionResetError

        lines = raw_head[:-4].split(b"\r\n")
        _, code, status = lines[0].decode().split(" ", 2)
        header = {}
        cookies = {}
        for line in lines[1:]:
            if line:
                key, value = line.decode().split(":", 1)
                key = key.strip().title()
                value = value.strip()
                if key == "Set-Cookie":
                    name, value = value.split(";", 1)[0].split("=", 1)
                    cookies[name] = value
                else:
                    header[key] = value
        return HttpResponse(int(code), status, header, await cls._read_all(header, reader), cookies)

    @classmethod
    @overload
    async def _request(
        cls,
        host: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        method: str,
        path: str,
        header: dict[str, str] | None = None,
        body: bytes | None = None,
        cookies: dict[str, str] | None = None,
        wait_rsp: Literal[True] = True,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> HttpResponse: ...

    @classmethod
    @overload
    async def _request(
        cls,
        host: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        method: str,
        path: str,
        header: dict[str, str] | None = None,
        body: bytes | None = None,
        cookies: dict[str, str] | None = None,
        wait_rsp: Literal[False] = False,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None: ...

    @classmethod
    async def _request(
        cls,
        host: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        method: str,
        path: str,
        header: dict[str, str] | None = None,
        body: bytes | None = None,
        cookies: dict[str, str] | None = None,
        wait_rsp: bool = True,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> HttpResponse | None:
        if not loop:
            loop = asyncio.get_running_loop()
        header = {
            "Host": host,
            "Connection": "close",
            "User-Agent": "HttpCat/1.1",
            "Accept-Encoding": "gzip, deflate",
            "Content-Length": "0" if not body else str(len(body)),
            **(header if header else {}),
        }
        if cookies:
            header["Cookie"] = "; ".join([f"{k}={v}" for k, v in cookies.items()])

        writer.write(cls._encode_header(method, path, header))
        if body:
            writer.write(body)
        await writer.drain()

        if wait_rsp:
            try:
                return await cls._parse_response(reader)
            finally:
                if header["Connection"] == "close":
                    loop.call_soon(writer.close)

    @classmethod
    async def request(
        cls,
        method: str,
        url: str,
        header: dict[str, str] | None = None,
        body: bytes | None = None,
        cookies: dict[str, str] | None = None,
        follow_redirect=True,
        max_redirect=10,
        conn_timeout=0,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> HttpResponse:
        address, path, ssl = cls._parse_url(url)
        if conn_timeout:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(*address, ssl=ssl), conn_timeout)
        else:
            reader, writer = await asyncio.open_connection(*address, ssl=ssl)
        resp = await cls._request(address[0], reader, writer, method, path, header, body, cookies, True, loop)
        _logger.debug(f"request({method})[{resp.code}]: {url}")
        if resp.code // 100 == 3 and follow_redirect and max_redirect > 0:
            return await cls.request(
                method, resp.header["Location"], header, body, cookies, follow_redirect, max_redirect - 1
            )
        else:
            return resp

    async def send_request(
        self,
        method: str,
        path: str,
        body=None,
        follow_redirect=True,
        conn_timeout=0,
        max_redirect=10,
    ) -> HttpResponse:
        if self._stop_flag:
            raise AssertionError("connection stopped")
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            redirects = 0
            while True:
                resp: HttpResponse | None = None
                for attempt in range(2):
                    await self._ensure_connection(conn_timeout)
                    reader, writer = self._reader, self._writer
                    if reader is None or writer is None:
                        raise ConnectionError("connection not established")
                    try:
                        resp = await self._request(
                            self.host,
                            reader,
                            writer,
                            method,
                            path,
                            self.header,
                            body,
                            self.cookie,
                            True,
                        )
                        break
                    except (ConnectionError, asyncio.IncompleteReadError, EOFError):
                        await self._close_connection()
                        if attempt:
                            raise
                if resp is None:
                    raise ConnectionError("empty response")

                _logger.debug(
                    f"send_request({method})[{resp.code}]: "
                    f"http{'s' if self.ssl else ''}://{self.host}:{self.port}{path}"
                )
                if resp.cookies:
                    self.cookie.update(resp.cookies)

                request_close = self.header.get("Connection", "").casefold() == "close"
                response_close = resp.header.get("Connection", "").casefold() == "close"
                has_boundary = "Content-Length" in resp.header or resp.header.get("Transfer-Encoding") == "chunked"
                if request_close or response_close or not has_boundary:
                    await self._close_connection()

                if resp.code // 100 != 3 or not follow_redirect:
                    return resp
                if redirects >= max_redirect:
                    raise RuntimeError("too many redirects")
                redirects += 1
                path = resp.header["Location"]

    async def _ensure_connection(self, conn_timeout: int = 0) -> None:
        if self._reader and self._writer and not self._writer.is_closing() and not self._reader.at_eof():
            return
        await self._close_connection()
        if conn_timeout:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port, ssl=self.ssl),
                conn_timeout,
            )
        else:
            reader, writer = await asyncio.open_connection(self.host, self.port, ssl=self.ssl)
        self._reader = reader
        self._writer = writer
        _logger.debug(f"connected to {self.host}:{self.port}")

    async def _close_connection(self) -> None:
        writer, reader = self._writer, self._reader
        self._reader, self._writer = None, None
        if writer:
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
        if reader:
            reader.feed_eof()

    async def close(self) -> None:
        self._stop_flag = True
        await self._close_connection()

    async def __aenter__(self):
        self._stop_flag = False
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
