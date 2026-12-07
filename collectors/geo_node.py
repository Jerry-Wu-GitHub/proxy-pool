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
    以及 ``protocols``（该代理支持的协议列表）。接口分页返回数据，
    这里按最近检测时间倒序抓取前若干页，以获取数量可观且较新的代理。
    """

    id: ClassVar[str] = "GEO_NODE"

    DEFAULT_BASE_URL = URL("https://proxylist.geonode.com/")

    DEFAULT_REFRESH_INTERVAL = 300

    # 每页条数（接口上限）
    DEFAULT_PAGE_SIZE: ClassVar[int] = 500

    # 单次刷新最多抓取的页数
    DEFAULT_MAX_PAGES: ClassVar[int] = 10

    @override
    async def refresh(self, **kwargs) -> None:
        """
        分页请求 GeoNode API 并解析代理列表写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `params`、`timeout`）。
        """
        params = dict(kwargs.pop("params", {}))
        params.setdefault("limit", self.DEFAULT_PAGE_SIZE)
        params.setdefault("sort_by", "lastChecked")
        params.setdefault("sort_type", "desc")

        # 同一 socket 可能在不同分页/协议中出现，用集合去重
        seen: set[tuple[str, int, Scheme]] = set()
        for page in range(1, self.DEFAULT_MAX_PAGES + 1):
            params["page"] = page
            response = await self.request(
                method="GET",
                subpath="api/proxy-list",
                params=params,
                **kwargs
            )
            # 非 2xx 响应直接抛错，由基类统一记录并安排重试
            response.raise_for_status()

            try:
                payload = response.json()
            except ValueError:
                # 数据源被限流或维护时可能返回非 JSON 内容，结束本轮刷新
                logger.warning("GeoNode 返回了无法解析的响应，跳过本轮刷新")
                break

            entries = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(entries, list):
                # 缺少 data 字段或类型不符：按空列表处理
                if payload is not None:
                    logger.warning("GeoNode 响应缺少 data 列表，跳过本轮刷新")
                break

            # 最后一页不足一页时说明已没有更多数据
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
                    # SOCKS4 不被底层 httpcore 支持，跳过以避免无效检测
                    if protocol == "socks4":
                        continue
                    # ``https`` 表示该 HTTP 代理支持 HTTPS 目标，
                    # 与仓库中其他采集器一致按 `Scheme.HTTP` 采集
                    if protocol == "https":
                        scheme = Scheme.HTTP
                    else:
                        try:
                            scheme = Scheme(protocol)
                        except (TypeError, ValueError):
                            # 忽略无法识别（或类型异常）的协议
                            continue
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

            if len(entries) < self.DEFAULT_PAGE_SIZE:
                break

        # 更新刷新时间
        await super().refresh()
