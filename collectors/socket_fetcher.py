"""
基于纯文本 socket 列表的采集器基类。

适用于返回 ``ip:port`` 纯文本的数据源（如 89IP），
统一负责请求、正则解析、去重以及按协议展开。
"""

from collections.abc import Iterator
from typing import ClassVar, Optional, Union, override

from httpx import AsyncClient
from yarl import URL

from ..data_models import Proxy, Scheme
from ..utils.regex import SOCKET_PATTERN
from .base import BaseCollector


class SocketFetcher(BaseCollector):
    """
    采集“纯文本 socket 列表”的采集器基类。

    子类需要定义 `DEFAULT_SUB_PATH`（单一路径）或 `DEFAULT_SUB_PATHS`
    （按协议拆分的多个路径），也可以在构造时通过 `subpath` 覆盖。
    解析逻辑对所有子类一致：从响应文本中提取所有 ``ip:port``，并按
    `DEFAULT_SCHEMES`（或各路径对应的协议）生成 `Proxy`。数据源未声明
    协议时默认生成全部协议，交由后续检测环节筛选出真正可用的组合。
    """

    id: ClassVar[str] = "SOCKET_FETCHER"

    # 默认要 GET 的路径；子类可定义它或定义 `DEFAULT_SUB_PATHS`
    DEFAULT_SUB_PATH: ClassVar[str]

    # 单一路径下为其 socket 生成的协议；数据源未声明协议时默认生成全部协议，
    # 已声明协议的子类可覆盖为只生成对应协议
    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = tuple(Scheme)

    # 按协议拆分多个路径的数据源：``{子路径: 该路径 socket 对应的协议}``。
    # 定义后会在一次刷新中依次抓取，每个 socket 只按所属路径的协议展开
    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {}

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
            subpath = getattr(self, "DEFAULT_SUB_PATH", None)
        if subpath is None and not self.DEFAULT_SUB_PATHS:
            raise TypeError(
                f"{type(self).__name__} 必须定义 DEFAULT_SUB_PATH / "
                "DEFAULT_SUB_PATHS，或在构造时传入 subpath"
            )
        self.subpath = subpath


    def _iter_endpoints(self) -> Iterator[tuple[str, tuple[Scheme, ...]]]:
        """
        列出本次刷新要抓取的 ``(子路径, 协议元组)``。

        构造时传入 `subpath`（或子类定义 `DEFAULT_SUB_PATH`）时只抓取该路径，
        协议取 `DEFAULT_SCHEMES`；否则使用 `DEFAULT_SUB_PATHS` 中的全部路径。
        """
        if self.subpath is not None:
            yield self.subpath, self.DEFAULT_SCHEMES
            return
        yield from self.DEFAULT_SUB_PATHS.items()


    @override
    async def refresh(self, **kwargs) -> None:
        """
        下载代理列表并解析出所有 ``ip:port`` 写入缓存。

        Args:
            kwargs: 透传给 `BaseProvider.request` 的参数（如 `timeout`、`headers`）。
        """
        # 页面中可能出现重复的 socket，用集合去重；同一 socket 在不同协议
        # 列表中分别出现时，应各生成一个对应协议的 Proxy，因此去重键包含 scheme
        seen: set[tuple[str, int, Scheme]] = set()
        for subpath, schemes in self._iter_endpoints():
            response = await self.request(
                method="GET",
                subpath=subpath,
                **kwargs
            )
            # 非 2xx 响应直接抛错，由基类统一记录并安排重试
            response.raise_for_status()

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
