"""
sunny9577/proxy-scraper 代理列表采集器。
"""

import logging
from typing import ClassVar, override

from yarl import URL

from ..data_models import Proxy, Scheme
from .base import BaseCollector

logger = logging.getLogger(__name__)


class Sunny9577(BaseCollector):
    """
    从 sunny9577/proxy-scraper 的 GitHub 仓库采集代理。

    仓库的 ``proxies.json`` 以列表形式给出代理，每一项包含 ``ip``、``port``
    与 ``type``（如 ``HTTP/HTTPS``、``socks5``）。与纯文本列表不同，这里可以
    按数据源声明的协议生成 `Proxy`，无需再展开成全部协议。
    """

    id: ClassVar[str] = "SUNNY_9577"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    # ``type``（小写）到协议元组的映射；https 与 HTTP/HTTPS 都表示支持
    # HTTPS 目标的 HTTP 代理，按 `Scheme.HTTP` 采集
    DEFAULT_TYPE_SCHEMES: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "http": (Scheme.HTTP,),
        "https": (Scheme.HTTP,),
        "http/https": (Scheme.HTTP,),
        "socks4": (Scheme.SOCKS4,),
        "socks5": (Scheme.SOCKS5,),
        "socks4/5": (Scheme.SOCKS4, Scheme.SOCKS5),
    }

    @override
    async def refresh(self, **kwargs) -> None:
        """
        请求 ``proxies.json`` 并按 ``type`` 解析代理写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `timeout`）。
        """
        response = await self.request(
            method="GET",
            subpath="sunny9577/proxy-scraper/master/proxies.json",
            **kwargs
        )
        # 非 2xx 响应直接抛错，由基类统一记录并安排重试
        response.raise_for_status()

        try:
            entries = response.json()
        except ValueError:
            logger.warning("Sunny9577 返回了无法解析的响应，跳过本轮刷新")
            entries = []
        if not isinstance(entries, list):
            if entries:
                logger.warning("Sunny9577 响应不是列表，跳过本轮刷新")
            entries = []

        seen: set[tuple[str, int, Scheme]] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                continue

            host = entry.get("ip")
            port_str = entry.get("port")
            if not isinstance(host, str) or not host.strip() or port_str is None:
                continue
            try:
                port = int(port_str)
            except (TypeError, ValueError):
                continue
            # 数据源可能给出 0 等非法端口，统一过滤
            if not 0 < port <= 65535:
                continue

            type_key = str(entry.get("type", "")).strip().lower()
            schemes = self.DEFAULT_TYPE_SCHEMES.get(type_key)
            if not schemes:
                continue

            for scheme in schemes:
                key = (host, port, scheme)
                if key in seen:
                    continue
                seen.add(key)
                self._cache.append(
                    Proxy(
                        host=host,
                        port=port,
                        scheme=scheme
                    )
                )

        # 更新刷新时间
        await super().refresh()
