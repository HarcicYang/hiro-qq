import time
import json
import asyncio
from urllib import parse

from .httpcat import HttpCat
from .log import log

_logger = log.fork("sign_provider")

SIGN_PKG_LIST = frozenset(
    {
        "trpc.o3.ecdh_access.EcdhAccess.SsoEstablishShareKey",
        "trpc.o3.ecdh_access.EcdhAccess.SsoSecureAccess",
        "trpc.o3.report.Report.SsoReport",
        "trpc.o3.ecdh_access.EcdhAccess.SsoSecureA2Access",
        "trpc.o3.ecdh_access.EcdhAccess.SsoSecureA2Establish",
        "MessageSvc.PbSendMsg",
        "trpc.group.long_msg_interface.MsgService.SsoRecvLongMsg",
        "trpc.group.long_msg_interface.MsgService.SsoSendLongMsg",
        "trpc.msg.msg_svc.MsgService.SsoReadedReport",
        "trpc.msg.msg_svc.MsgService.SsoC2CRecallMsg",
        "wtlogin.trans_emp",
        "wtlogin.login",
        "trpc.login.ecdh.EcdhService.SsoKeyExchange",
        "trpc.login.ecdh.EcdhService.SsoNTLoginPasswordLogin",
        "trpc.login.ecdh.EcdhService.SsoNTLoginEasyLogin",
        "trpc.login.ecdh.EcdhService.SsoNTLoginPasswordLoginNewDevice",
        "trpc.login.ecdh.EcdhService.SsoNTLoginEasyLoginUnusualDevice",
        "trpc.login.ecdh.EcdhService.SsoNTLoginPasswordLoginUnusualDevice",
        "trpc.login.ecdh.EcdhService.SsoNTLoginAuthLogin",
        "trpc.login.ecdh.EcdhService.SsoNTLoginAuthCodeLogin",
        "trpc.qqhb.qqhb_proxy.Handler.sso_handle",
        "QQConnectLogin.auth",
        "QQConnectLogin.pre_auth",
        "OidbSvcTrpcTcp.0x11ec_1",
        "OidbSvcTrpcTcp.0x758_1",
        "OidbSvcTrpcTcp.0x7c2_5",
        "OidbSvcTrpcTcp.0x10db_1",
        "OidbSvcTrpcTcp.0x8a1_7",
        "OidbSvcTrpcTcp.0x89a_0",
        "OidbSvcTrpcTcp.0x89a_15",
        "OidbSvcTrpcTcp.0x88d_0",
        "OidbSvcTrpcTcp.0x88d_14",
        "OidbSvcTrpcTcp.0x112a_1",
        "OidbSvcTrpcTcp.0x112a_2",
        "OidbSvcTrpcTcp.0x587_74",
        "OidbSvcTrpcTcp.0x1100_1",
        "OidbSvcTrpcTcp.0x1102_1",
        "OidbSvcTrpcTcp.0x1103_1",
        "OidbSvcTrpcTcp.0x1107_1",
        "OidbSvcTrpcTcp.0x1105_1",
        "OidbSvcTrpcTcp.0xf88_1",
        "OidbSvcTrpcTcp.0xf89_1",
        "OidbSvcTrpcTcp.0xf57_1",
        "OidbSvcTrpcTcp.0xf57_106",
        "OidbSvcTrpcTcp.0xf57_9",
        "OidbSvcTrpcTcp.0xf55_1",
        "OidbSvcTrpcTcp.0xf67_1",
        "OidbSvcTrpcTcp.0xf67_5",
        "OidbSvcTrpcTcp.0x6d9_4",
        "trpc.login.ecdh.EcdhService.SsoQRLoginGenQr",
        "ConnAuthSvr.fast_qq_login",
        "ConnAuthSvr.sdk_auth_api",
        "ConnAuthSvr.sdk_auth_api_emp",
        "MsgProxy.SendMsg",
        "OidbSvcTrpcTcp.0x101e_1",
        "OidbSvcTrpcTcp.0x101e_2",
        "OidbSvcTrpcTcp.0xf65_1",
        "OidbSvcTrpcTcp.0xf65_10",
        "OidbSvcTrpcTcp.0xf6e_1",
        "OidbSvcTrpcTcp.0xfa5_1",
        "trpc.group_pro.msgproxy.sendmsg",
        "trpc.passwd.manager.PasswdManager.SetPasswd",
        "trpc.passwd.manager.PasswdManager.VerifyPasswd",
        "wtlogin_device.login",
        "wtlogin_device.tran_sim_emp",
        "trpc.login.ecdh.EcdhService.SsoNTLoginTGTExchangeFastLogin",
        "trpc.ecom.api_gateway.ApiGateway.SsoForward",
        "OidbSvcTrpcTcp.0x917b_1",
        "OidbSvcTcp.0x102a",
        "OidbSvcTrpcTcp.0x102a_0",
        "OidbSvcTrpcTcp.0x102a_1",
        "OidbSvc.0xcd5",
        "OidbSvcTrpcTcp.0xcd5",
        "OidbSvcTrpcTcp.0xcd5_0",
        "OidbSvc.0xdc2_34",
        "OidbSvcTrpcTcp.0xdc2_58",
        "OidbSvcTrpcTcp.0xdc2_59",
        "OidbSvcTrpcTcp.0x10c8_2",
        "OidbSvcTrpcTcp.0x93d7_1",
        "OidbSvc.0xb77_9",
        "OidbSvcTrpcTcp.0x112e_1",
        "OidbSvcTrpcTcp.0x10c8_1",
        "OidbSvcTrpcTcp.0x962a_1",
        "OidbSvcTrpcTcp.0x9409_7",
        "OidbSvcTrpcTcp.0x9409_10",
        "OidbSvcTrpcTcp.0x9409_11",
        "OidbSvcTrpcTcp.0x9409_12",
        "OidbSvcTrpcTcp.0x9409_13",
        "OidbSvcTrpcTcp.0x9409_14",
        "OidbSvcTrpcTcp.0x9409_15",
        "OidbSvcTrpcTcp.0x9409_16",
        "OidbSvcTrpcTcp.0x9409_18",
        "OidbSvcTrpcTcp.0x101b_1",
        "trpc.login.ecdh.EcdhService.SsoNTLoginRefreshTicket",
    }
)
SIGN_PKG_SET = SIGN_PKG_LIST


def sign_provider(upstream_url: str, uin: int, guid: str, qua: str):
    purl = parse.urlparse(upstream_url)
    token = purl.username or None
    netloc = (purl.hostname or "") + (f":{purl.port}" if purl.port else "")
    url = parse.urlunparse(purl._replace(netloc=netloc))
    address, target_path, use_ssl = HttpCat._parse_url(url)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    session = HttpCat(*address, headers=headers, ssl=use_ssl)
    guid_lower = guid.lower()

    async def get_sign(cmd: str, seq: int, buf: bytes) -> dict:
        if cmd not in SIGN_PKG_LIST:
            return {}

        params = {
            "uin": uin,
            "command": cmd,
            "seq": seq,
            "body": buf.hex(),
            "guid": guid_lower,
            "qua": qua,
        }
        body = json.dumps(params).encode("utf-8")

        max_retries = 3
        for attempt in range(max_retries):
            try:
                start_time = time.time()
                ret = await session.send_request("POST", target_path, body=body)
                if ret.code != 200:
                    raise ConnectionError(ret.code, ret.body)

                data = ret.json()
                code = data.get("code", 0)
                if code != 0:
                    _logger.error(f"Sign server returned error: ({code}) {data.get('message')}")
                    if attempt < max_retries - 1:
                        backoff = 2**attempt
                        _logger.warning(f"重试签名请求 ({attempt + 1}/{max_retries})，{backoff}s 后重试...")
                        await asyncio.sleep(backoff)
                        continue
                    return {}

                _logger.debug(f"signed for [{cmd}:{seq}]({(time.time() - start_time) * 1000:.2f}ms)")
                break
            except Exception:
                if attempt < max_retries - 1:
                    backoff = 2**attempt
                    _logger.exception(f"签名请求失败 ({attempt + 1}/{max_retries})，{backoff}s 后重试:")
                    await asyncio.sleep(backoff)
                else:
                    _logger.exception("Unexpected error on sign request:")
                    raise ConnectionError("Max retries exceeded")

        value = data["value"]
        return {
            "sign": value["sec_sign"],
            "token": value["sec_token"],
            "extra": value["sec_extra"],
        }

    async def close() -> None:
        await session.close()

    get_sign.close = close  # type: ignore[attr-defined]
    return get_sign


def _extract_hex(value: object) -> bytes:
    while isinstance(value, dict):
        value = value.get("value") or value.get("data") or value.get("hex")
    if not isinstance(value, str) or not value:
        return b""
    try:
        return bytes.fromhex(value)
    except ValueError:
        return b""


class AndroidSignProvider:
    def __init__(self, upstream_url: str, uin: int, guid: str, qua: str, version: str, sdk_version: str = ""):
        purl = parse.urlparse(upstream_url)
        self._token = purl.username or None
        netloc = (purl.hostname or "") + (f":{purl.port}" if purl.port else "")
        self._url = parse.urlunparse(purl._replace(netloc=netloc))
        self._uin = uin
        self._guid = guid
        self._qua = qua
        self._version = version
        self._sdk_version = sdk_version
        self._sign_pkgs = SIGN_PKG_SET | {
            "OidbSvcTrpcTcp.0xfe1_2",
            "OidbSvcTrpcTcp.0xfe1_8",
            "OidbSvcTrpcTcp.0xe37_1700",
        }
        self._guid_lower = guid.lower()
        self._guid_upper = guid.upper()
        self._request_headers = {"Content-Type": "application/json"}
        if self._token:
            self._request_headers["Authorization"] = f"Bearer {self._token}"
        address, base_path, use_ssl = HttpCat._parse_url(self._url)
        self._session = HttpCat(*address, headers=self._request_headers, ssl=use_ssl)
        self._base_path = base_path.rstrip("/")

    def _headers(self) -> dict:
        return dict(self._request_headers)

    async def _request(self, endpoint: str, params: dict) -> dict:
        ret = await self._session.send_request(
            "POST", f"{self._base_path}/{endpoint}", body=json.dumps(params).encode("utf-8")
        )
        if ret.code != 200:
            raise ConnectionError(ret.code, ret.body)
        data = ret.json()
        if data.get("code", 0) != 0:
            raise ConnectionError(f"({data.get('code')}) {data.get('msg') or data.get('message')}")
        return data

    async def get_energy(self, data: str) -> bytes:
        try:
            rsp = await self._request(
                "energy",
                {
                    "uin": self._uin,
                    "data": data,
                    "guid": self._guid_upper,
                    "ver": self._sdk_version,
                    "version": self._version,
                    "qua": self._qua,
                },
            )
            value = rsp.get("value") or rsp.get("data")
            energy = _extract_hex(value)
            if not energy:
                _logger.warning(f"unexpected energy response: {rsp}")
            return energy
        except Exception:
            _logger.exception("get energy failed")
            return b""

    async def get_debug_xwid(self, data: str) -> bytes:
        try:
            rsp = await self._request(
                "get_tlv553",
                {
                    "uin": self._uin,
                    "data": data,
                    "guid": self._guid_upper,
                    "version": self._version,
                    "qua": self._qua,
                },
            )
            value = rsp.get("value") or rsp.get("data")
            attach = _extract_hex(value)
            if not attach:
                _logger.warning(f"unexpected tlv553 response: {rsp}")
            return attach
        except Exception:
            _logger.exception("get tlv553 failed")
            return b""

    async def __call__(self, cmd: str, seq: int, buf: bytes) -> dict:
        if cmd not in self._sign_pkgs:
            return {}

        params = {
            "uin": self._uin,
            "cmd": cmd,
            "seq": seq,
            "buffer": buf.hex(),
            "guid": self._guid_lower,
            "version": self._version,
            "qua": self._qua,
        }
        body = json.dumps(params).encode("utf-8")

        max_retries = 3
        for attempt in range(max_retries):
            try:
                start_time = time.time()
                ret = await self._session.send_request("POST", self._base_path, body=body)
                if ret.code != 200:
                    raise ConnectionError(ret.code, ret.body)

                data = ret.json()
                code = data.get("code", 0)
                if code != 0:
                    _logger.error(f"Sign server returned error: ({code}) {data.get('msg')}")
                    if attempt < max_retries - 1:
                        backoff = 2**attempt
                        _logger.warning(f"重试签名请求 ({attempt + 1}/{max_retries})，{backoff}s 后重试...")
                        await asyncio.sleep(backoff)
                        continue
                    return {}

                _logger.debug(f"signed for [{cmd}:{seq}]({(time.time() - start_time) * 1000:.2f}ms)")
                break
            except Exception:
                if attempt < max_retries - 1:
                    backoff = 2**attempt
                    _logger.exception(f"签名请求失败 ({attempt + 1}/{max_retries})，{backoff}s 后重试:")
                    await asyncio.sleep(backoff)
                else:
                    _logger.exception("Unexpected error on sign request:")
                    raise ConnectionError("Max retries exceeded")

        value = data["data"]
        return {
            "sign": value["sign"],
            "token": value["token"],
            "extra": value["extra"],
        }

    async def close(self) -> None:
        await self._session.close()


def sign_provider_android(upstream_url: str, uin: int, guid: str, qua: str, version: str, sdk_version: str = ""):
    return AndroidSignProvider(upstream_url, uin, guid, qua, version, sdk_version)


async def fetch_appinfo(upstream_url: str):
    from ..info.app import AppInfo

    purl = parse.urlparse(upstream_url)
    token = purl.username or None
    netloc = (purl.hostname or "") + (f":{purl.port}" if purl.port else "")
    url = parse.urlunparse(purl._replace(netloc=netloc)) + "/appinfo_v2"

    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        ret = await HttpCat.request("GET", url, header=headers)
        if ret.code != 200:
            _logger.warning(f"fetch appinfo failed: http {ret.code}")
            return None

        data = ret.json()
        if data.get("code", 0) != 0:
            _logger.warning(f"fetch appinfo failed: ({data.get('code')}) {data.get('msg') or data.get('message')}")
            return None

        value = data.get("data") or data.get("value")
        if not value:
            return None

        sdk = value.get("sdk_info") or {}
        return AppInfo(
            os=value["os"],
            kernel=value["kernel"],
            vendor_os=value["vendor_os"],
            current_version=value["current_version"],
            misc_bitmap=sdk.get("misc_bit_map", 0),
            pt_version=value["pt_version"],
            pt_os_version=value.get("sso_version", 5),
            package_name=value["package_name"],
            wtlogin_sdk=sdk.get("sdk_version", ""),
            app_id=value["app_id"],
            sub_app_id=value["sub_app_id"],
            app_id_qrcode=value.get("app_id_qrcode") or value["app_id"],
            app_client_version=value.get("app_client_version", 0),
            main_sigmap=sdk.get("main_sig_map", 0),
            sub_sigmap=sdk.get("sub_sig_map", 0),
            nt_login_type=value.get("nt_login_type", 1),
            qua=value.get("qua", ""),
        )
    except Exception:
        _logger.exception("fetch appinfo failed")
        return None
