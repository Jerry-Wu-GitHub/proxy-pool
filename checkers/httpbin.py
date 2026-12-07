"""
基于 httpbin.org 的代理检测器。
"""

import asyncio
import logging
import re
import time
from typing import ClassVar, override

import httpx
from yarl import URL

from ..data_models import Anonymity, Proxy, ProxyStatus
from .base import BaseChecker

logger = logging.getLogger(__name__)


class HttpBin(BaseChecker):
    """
    借助 httpbin.org 检测代理的连通性、可用性与匿名级别。

    检测流程：

    1. 经代理请求 ``/get``，拿到合法 JSON 即视为可用，并记录请求耗时；
    2. 将响应中的 ``origin``、``headers`` 与直连出口 IP 对比，
       判定代理是否会泄露真实 IP，或暴露“正在使用代理”这一事实。

    直连出口 IP 从 ``/ip`` 获取，并按 `IP_CACHE_TTL` 缓存，
    避免每次检测都额外发起一次直连请求。
    """

    id: ClassVar[str] = "HTTP_BIN"

    DEFAULT_BASE_URL = URL("https://httpbin.org/")

    # 直连出口 IP 的缓存时间（秒）
    IP_CACHE_TTL: ClassVar[float] = 600

    # 直连出口 IP 获取失败后的重试间隔（秒）
    IP_RETRY_INTERVAL: ClassVar[float] = 60

    # 可能暴露“正在使用代理”的请求头（小写）
    PROXY_HEADERS: ClassVar[frozenset[str]] = frozenset({
        "via",
        "forwarded",
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-proto",
        "x-forwarded-port",
        "x-forwarded-server",
        "x-real-ip",
        "x-client-ip",
        "client-ip",
        "x-originating-ip",
        "x-remote-ip",
        "x-remote-addr",
        "x-proxy-id",
        "x-proxyuser-ip",
        "proxy-agent",
        "proxy-connection",
        "x-proxy-connection",
    })

    def __init__(
        self,
        *args,
        **kwargs
    ):
        # 跟随重定向，兼容自建 httpbin 的端口跳转/协议跳转
        kwargs.setdefault("follow_redirects", True)
        super().__init__(*args, **kwargs)

        # 直连出口 IP 缓存
        self._public_ips: frozenset[str] | None = None
        self._public_ips_expire_at: float = 0.0
        self._public_ips_lock = asyncio.Lock()


    @override
    async def check(self, proxy: Proxy) -> ProxyStatus:
        """
        经 `proxy` 请求 httpbin 的 ``/get`` 接口并返回检测状态。

        参数:
            proxy: 待检测的代理。

        返回:
            本次检测的连通性、可用性、响应时间与匿名级别。
        """
        try:
            client = self._proxy_client(proxy)
        except (ImportError, ValueError):
            # 缺少 socksio 依赖，或 httpcore 不支持的协议（如 SOCKS4）
            logger.debug("代理 %s 的协议不受支持", proxy, exc_info=True)
            return ProxyStatus()

        started_at = time.perf_counter()
        try:
            # SOCKS5 握手不受 httpx 的 connect 超时约束，用外层超时兜底，
            # 避免代理挂起时永久占用检测协程
            async with asyncio.timeout(self._timeout * 2):
                response = await client.get(str(self.get_url("get")))
        except TimeoutError:
            logger.debug("代理 %s 检测超时", proxy, exc_info=True)
            return ProxyStatus(
                reachable=True,
                usable=False,
                response_time_ms=(time.perf_counter() - started_at) * 1000,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.UnsupportedProtocol):
            # TCP 层未能连上代理
            logger.debug("代理 %s 不可达", proxy, exc_info=True)
            return ProxyStatus()
        except httpx.HTTPError:
            # 已连上代理，但请求未能正常完成（如 CONNECT 被拒绝、读超时）
            logger.debug("代理 %s 请求失败", proxy, exc_info=True)
            return ProxyStatus(
                reachable=True,
                usable=False,
                response_time_ms=(time.perf_counter() - started_at) * 1000,
            )
        except Exception:
            # 某些 SOCKS5 代理会返回畸形握手响应（socksio.ProtocolError）等，
            # 不能让单个代理的异常中断检测流程
            logger.debug("代理 %s 检测失败", proxy, exc_info=True)
            return ProxyStatus(
                reachable=True,
                usable=False,
                response_time_ms=(time.perf_counter() - started_at) * 1000,
            )
        finally:
            # 关闭连接同样可能挂起，限制耗时，避免拖垮检测协程
            try:
                async with asyncio.timeout(5):
                    await client.aclose()
            except Exception:
                logger.debug("关闭代理 %s 的客户端失败", proxy, exc_info=True)

        response_time_ms = (time.perf_counter() - started_at) * 1000
        payload = self._parse_payload(response)
        if payload is None:
            logger.debug(
                "代理 %s 未返回有效的 httpbin 响应（HTTP %d）",
                proxy,
                response.status_code,
            )
            return ProxyStatus(
                reachable=True,
                usable=False,
                response_time_ms=response_time_ms,
            )

        public_ips = await self._get_public_ips()
        return ProxyStatus(
            reachable=True,
            usable=True,
            response_time_ms=response_time_ms,
            anonymity_level=self._classify_anonymity(payload, public_ips),
        )


    async def _get_public_ips(self) -> frozenset[str]:
        """
        获取直连出口 IP 集合，结果按 `IP_CACHE_TTL` 缓存。

        失败时缓存空集合，并在 `IP_RETRY_INTERVAL` 后重试；
        此时匿名级别只能依据代理暴露的请求头判断。
        """
        now = time.monotonic()
        if self._public_ips is not None and now < self._public_ips_expire_at:
            return self._public_ips

        async with self._public_ips_lock:
            # 双重检查：等锁期间可能已有其他协程完成刷新
            now = time.monotonic()
            if self._public_ips is not None and now < self._public_ips_expire_at:
                return self._public_ips

            try:
                response = await self.request(
                    method="GET",
                    subpath="ip",
                    timeout=self._timeout,
                )
                response.raise_for_status()
                payload = response.json()
                origin = payload.get("origin") if isinstance(payload, dict) else None
                if not isinstance(origin, str) or not origin.strip():
                    raise ValueError("响应缺少 origin 字段")
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("获取直连出口 IP 失败：%s", exc)
                public_ips = frozenset()
                ttl = self.IP_RETRY_INTERVAL
            else:
                public_ips = self._split_origin(origin)
                ttl = self.IP_CACHE_TTL

            self._public_ips = public_ips
            self._public_ips_expire_at = time.monotonic() + ttl
            return public_ips


    @classmethod
    def _classify_anonymity(
        cls,
        payload: dict,
        public_ips: frozenset[str],
    ) -> Anonymity:
        """
        根据 ``/get`` 的响应判定匿名级别。

        真实 IP 出现在 ``origin`` 或任意请求头中 → 透明；
        否则只要出现代理相关请求头 → 匿名；两者都不满足 → 高匿。
        """
        if cls._leaks_public_ip(payload, public_ips):
            return Anonymity.TRANSPARENT

        if any(
            isinstance(name, str) and name.lower() in cls.PROXY_HEADERS
            for name in payload["headers"]
        ):
            return Anonymity.ANONYMOUS

        return Anonymity.ELITE


    @classmethod
    def _leaks_public_ip(cls, payload: dict, public_ips: frozenset[str]) -> bool:
        """判断响应中是否出现了直连出口 IP。"""
        if not public_ips:
            # 无法得知真实 IP 时，只能退化为依据请求头判断
            return False

        if cls._split_origin(payload["origin"]) & public_ips:
            return True

        for value in payload["headers"].values():
            if isinstance(value, str) and cls._header_tokens(value) & public_ips:
                return True
        return False


    @staticmethod
    def _split_origin(origin: str) -> frozenset[str]:
        """把 httpbin 的 ``origin``（可能是逗号分隔的 IP 列表）拆成集合。"""
        return frozenset(
            part.strip().strip("[]")
            for part in origin.split(",")
            if part.strip()
        )


    @staticmethod
    def _header_tokens(value: str) -> set[str]:
        """拆分请求头值，兼容 ``ip1, ip2``、``for=ip``、``[ipv6]:port`` 等写法。"""
        return set(re.split(r"[\s,;=\"\[\]()]+", value))


    @staticmethod
    def _parse_payload(response: httpx.Response) -> dict | None:
        """解析 httpbin 响应；状态码、JSON 或字段结构不符合预期时返回 `None`。"""
        if not response.is_success:
            return None

        try:
            payload = response.json()
        except ValueError:
            return None

        if not isinstance(payload, dict):
            return None
        if not isinstance(payload.get("origin"), str):
            return None
        if not isinstance(payload.get("headers"), dict):
            return None
        return payload
