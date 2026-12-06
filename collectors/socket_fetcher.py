"""
基于纯文本 socket 列表的采集器基类。

适用于返回 ``ip:port`` 纯文本的数据源（如 89IP），
统一负责请求、正则解析、去重以及按协议展开。
"""

from typing import ClassVar, Optional, Union, override

from httpx import AsyncClient
from yarl import URL

from ..data_models import Proxy, Scheme
from ..utils.regex import SOCKET_PATTERN
from .base import BaseCollector


class SocketFetcher(BaseCollector):
    """
    采集“纯文本 socket 列表”的采集器基类。

    子类需要定义 `DEFAULT_SUB_PATH`（请求路径），也可以在构造时通过
    `subpath` 覆盖。解析逻辑对所有子类一致：从响应文本中提取所有
    ``ip:port``，并为每个 socket 生成全部协议（`Scheme`）的 `Proxy`，
    交由后续检测环节筛选出真正可用的组合。
    """

    id: ClassVar[str] = "SOCKET_FETCHER"

    # 默认要 GET 的路径；子类必须定义
    DEFAULT_SUB_PATH: ClassVar[str]

    def __init__(
        self,
        base_url: Optional[Union[str, URL]] = None,
        subpath: Optional[str] = None,
        *,
        refresh_interval: Optional[int | float] = None,
        http_client: Optional[AsyncClient] = None,
        **kwargs
    ):
        """
        Args:
            base_url: 数据源的基础 URL，缺省时使用子类的 `DEFAULT_BASE_URL`。
            subpath: 请求路径；缺省时使用子类的 `DEFAULT_SUB_PATH`。
            refresh_interval: 缓存刷新周期（秒），透传给 `BaseCollector`。
            http_client: 外部传入的 HTTP 客户端，透传给 `BaseCollector`。
            kwargs: 创建内部 HTTP 客户端时使用的参数。
        """
        super().__init__(
            base_url=base_url,
            refresh_interval=refresh_interval,
            http_client=http_client,
            **kwargs
        )

        if subpath is None:
            try:
                subpath = self.DEFAULT_SUB_PATH
            except AttributeError:
                raise TypeError(
                    f"{type(self).__name__} 必须定义 DEFAULT_SUB_PATH，"
                    "或在构造时传入 subpath"
                ) from None
        self.subpath = subpath


    @override
    async def refresh(self, **kwargs) -> None:
        """
        下载代理列表并解析出所有 ``ip:port`` 写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `timeout`、`headers`）。
        """
        response = await self.request(
            method="GET",
            subpath=self.subpath,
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
