"""
采集器基类：定义所有代理采集器共享的缓存、刷新与异步迭代协议。
"""

from abc import abstractmethod
import asyncio
from collections import deque
import logging
import time
from typing import AsyncIterator, ClassVar, Optional, Union

from httpx import AsyncClient
from yarl import URL

from ..data_models import Proxy
from ..providers import BaseProvider


logger = logging.getLogger(__name__)


class BaseCollector(BaseProvider):
    """
    Abstract base class for all collectors.

    All proxy collector implementations should inherit from this class.

    子类需要重载 `refresh`，部分子类可能还要重载 `__anext__`。

    本对象可以一直迭代，不会耗尽——会自动抓取最新数据。调用方必须自行终止。

    内部实行“懒抓取”策略——只有被迭代且缓存过期/耗尽时才抓取。
    """

    # 数据源的更新周期（秒）
    DEFAULT_REFRESH_INTERVAL: ClassVar[int | float] = 600

    # 刷新失败后的重试间隔（秒）；实际取它与刷新周期的较小值
    DEFAULT_RETRY_INTERVAL: ClassVar[int | float] = 30

    def __init__(
        self,
        base_url: Optional[Union[str, URL]] = None,
        *,
        refresh_interval: Optional[int | float] = None,
        http_client: Optional[AsyncClient] = None,
        **kwargs
    ):
        """
        Args:
            base_url: 数据源的基础 URL，缺省时使用子类的 `DEFAULT_BASE_URL`。
            refresh_interval: 缓存刷新周期（秒）。缺省或非正数时使用
                `DEFAULT_REFRESH_INTERVAL`。
            http_client: 外部传入的 HTTP 客户端；缺省时会自行创建，
                并由本对象负责关闭。
            kwargs: 创建内部 HTTP 客户端时使用的参数。
        """
        super().__init__(
            base_url=base_url,
            http_client=http_client,
            **kwargs
        )

        # 数据源更新周期
        if refresh_interval is None or refresh_interval <= 0:
            refresh_interval = self.DEFAULT_REFRESH_INTERVAL
        self._refresh_interval: Union[int, float] = refresh_interval

        # 缓存；迭代时从这里取走数据
        self._cache: deque[Proxy] = deque()

        # 上次成功刷新的时间（单调时钟，秒）
        self._refresh_at: float = 0.0

        # 下次允许刷新的时间（单调时钟，秒）。刷新失败时据此退避重试
        self._next_refresh_at: float = 0.0

        # 最近一次刷新出现的异常；刷新成功后清空
        self._last_error: Optional[Exception] = None

        # 刷新锁：保证同一时刻只有一个协程在抓取，避免并发时重复请求数据源
        self._refresh_lock = asyncio.Lock()


    def __aiter__(self) -> AsyncIterator[Proxy]:
        return self


    async def __anext__(self) -> Proxy:
        """
        Get a new proxy.

        Returns:
            Proxy: The new proxy.
        """
        while True:
            # 缓存尚未过期：直接复用，避免不必要的网络请求
            if self._cache and not self.need_refresh:
                return self._cache.popleft()

            async with self._refresh_lock:
                # 双重检查：等锁期间可能已有其他协程完成了刷新
                if self._cache and not self.need_refresh:
                    return self._cache.popleft()

                if self.need_refresh:
                    await self._refresh_safely()
                    if self._cache:
                        return self._cache.popleft()

            # 本轮拿不到数据（刷新失败或数据源为空），等下一轮再试
            await self._wait_for_refresh()


    @property
    def need_refresh(self) -> bool:
        """
        缓存是否已过期、需要重新抓取。

        刷新失败后，该属性会在一段退避时间后重新变为 `True`。
        """
        return time.monotonic() >= self._next_refresh_at


    @property
    def last_error(self) -> Optional[Exception]:
        """最近一次刷新抛出的异常；刷新成功后为 `None`。"""
        return self._last_error


    @abstractmethod
    async def refresh(self, **kwargs) -> None:
        """
        抓取最新数据并写入 `self._cache`。

        子类实现具体的请求与解析逻辑，并在末尾调用
        ``await super().refresh()`` 以更新刷新时间戳。
        """
        # 记录刷新时间，供 `need_refresh` 判断缓存是否过期
        self._refresh_at = time.monotonic()
        self._next_refresh_at = self._refresh_at + self._refresh_interval


    async def _refresh_safely(self) -> None:
        """
        刷新缓存；调用方必须已持有 `_refresh_lock`。

        异常不会向外传播：失败会被记录下来并安排退避重试，
        以保证迭代过程不会因单次网络故障而中断。
        """
        # 先清空旧缓存，避免过期数据与新数据混杂
        self._cache.clear()
        try:
            await self.refresh()
        except Exception as exc:
            # 只捕获普通异常；CancelledError 等 BaseException 应正常向上传播
            self._last_error = exc
            retry_delay = min(self._refresh_interval, self.DEFAULT_RETRY_INTERVAL)
            self._next_refresh_at = time.monotonic() + retry_delay
            logger.warning(
                "%s 刷新失败，%.1f 秒后重试",
                type(self).__name__,
                retry_delay,
                exc_info=exc
            )
        else:
            self._last_error = None
            # 兜底更新刷新时间：即使子类忘记调用 `super().refresh()` 也不会陷入热循环
            self._refresh_at = time.monotonic()
            self._next_refresh_at = self._refresh_at + self._refresh_interval


    async def _wait_for_refresh(self) -> None:
        """
        睡到下一次允许刷新为止；若已到时间则立即返回。
        """
        delay = self._next_refresh_at - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
