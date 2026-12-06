"""
GeoNode 公共代理列表采集器。
"""

import logging
from typing import ClassVar, override

from yarl import URL

from ..data_models import Proxy, Scheme
from .base import BaseCollector


logger = logging.getLogger(__name__)


class GeoNode(BaseCollector):
    """
    从 GeoNode 公共 API（proxylist.geonode.com）采集代理。

    接口返回 JSON，其中 ``data`` 列表的每一项包含 ``ip``、``port``
    以及 ``protocols``（该代理支持的协议列表）。
    """

    id: ClassVar[str] = "GEO_NODE"

    DEFAULT_BASE_URL = URL("https://proxylist.geonode.com/")

    DEFAULT_REFRESH_INTERVAL = 300

    @override
    async def refresh(self, **kwargs) -> None:
        """
        请求 GeoNode API 并解析代理列表写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `params`、`timeout`）。
        """
        response = await self.request(
            method="GET",
            subpath="api/proxy-list",
            **kwargs
        )
        # 非 2xx 响应直接抛错，由基类统一记录并安排重试
        response.raise_for_status()

        try:
            payload = response.json()
        except ValueError:
            # 数据源被限流或维护时可能返回非 JSON 内容，本轮视为无数据
            logger.warning("GeoNode 返回了无法解析的响应，跳过本轮刷新")
            payload = None

        entries = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            # 缺少 data 字段或类型不符：按空列表处理
            if payload is not None:
                logger.warning("GeoNode 响应缺少 data 列表，跳过本轮刷新")
            entries = []

        for data in entries:
            if not isinstance(data, dict):
                continue

            host = data.get("ip")
            port_str = data.get("port")
            if not host or port_str is None:
                continue
            try:
                port = int(port_str)
            except (TypeError, ValueError):
                continue
            # 正则/数据源可能给出 0 等非法端口，统一过滤
            if not 0 < port <= 65535:
                continue

            for protocol in data.get("protocols") or []:
                try:
                    scheme = Scheme(protocol)
                except (TypeError, ValueError):
                    # 忽略无法识别（或类型异常）的协议
                    continue
                self._cache.append(
                    Proxy(
                        host=host,
                        port=port,
                        scheme=scheme
                    )
                )

        # 更新刷新时间
        await super().refresh()
