"""
89IP 免费代理列表采集器。
"""

from typing import ClassVar, override

from yarl import URL

from ..data_models import Proxy, Scheme
from ..utils.regex import SOCKET_PATTERN
from .base import BaseCollector


class EightNineIp(BaseCollector):
    """
    从 89IP 下载接口（tqdl.html）采集代理。

    接口返回纯文本，每行一个 ``ip:port``。由于数据源不声明代理协议，
    这里为每个 socket 生成全部协议（`Scheme`）的 `Proxy`，
    交由后续检测环节筛选出真正可用的组合。
    """

    DEFAULT_BASE_URL = URL("https://www.89ip.cn/")

    # 15 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 15

    # 单次最多获取的条目数
    MAX_FETCH_NUM: ClassVar[int] = 9999


    @override
    async def refresh(self, **kwargs) -> None:
        """
        下载代理列表并解析出所有 ``ip:port`` 写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `timeout`、`headers`）。
        """
        response = await self.request(
            method="GET",
            subpath=f"tqdl.html?api=1&num={self.MAX_FETCH_NUM}",
            **kwargs
        )
        # 非 2xx 响应直接抛错，由基类统一记录并安排重试
        response.raise_for_status()

        # 页面中可能出现重复的 socket，用集合去重
        seen: set[tuple[str, int]] = set()
        for match in SOCKET_PATTERN.finditer(response.text):
            host = match.group("ip")
            try:
                port = int(match.group("port"))
            except ValueError:
                # 理论上正则已保证可解析，这里仅作防御
                continue
            # 端口 0 不可用（正则允许 0），跳过
            if not 0 < port <= 65535:
                continue
            if (host, port) in seen:
                continue
            seen.add((host, port))

            # 数据源未声明协议，四种协议都生成，后续由检测器判定可用性
            for scheme in Scheme:
                self._cache.append(
                    Proxy(
                        host=host,
                        port=port,
                        scheme=scheme
                    )
                )

        # 更新刷新时间
        await super().refresh()
