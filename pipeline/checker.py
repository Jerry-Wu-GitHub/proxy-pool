"""
检测阶段：在多个检测服务商之间轮询，失败时自动切换。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence

from ..checkers import BaseChecker
from ..data_models import Proxy, ProxyStatus

logger = logging.getLogger(__name__)


class CheckError(Exception):
    """
    所有检测器都未能完成检测。
    """


class CheckerPool:
    """
    检测器池：按轮询顺序选择检测器，单个检测器抛错时切换到下一个。

    对于“代理不可用”这类正常结果，`check` 会直接返回 `ProxyStatus`，
    不会触发切换。
    """

    def __init__(self, checkers: Sequence[BaseChecker]) -> None:
        """
        Args:
            checkers: 检测器集合，至少需要一个。
        """
        if not checkers:
            raise ValueError("CheckerPool 至少需要一个检测器")
        self._checkers = list(checkers)
        self._cursor = 0

    @property
    def checkers(self) -> tuple[BaseChecker, ...]:
        """池中的检测器。"""
        return tuple(self._checkers)

    def _next_index(self) -> int:
        index = self._cursor % len(self._checkers)
        self._cursor = (index + 1) % len(self._checkers)
        return index

    async def check(self, proxy: Proxy) -> ProxyStatus:
        """
        检测 `proxy`；依次尝试各检测器，直到有检测器成功返回。

        Raises:
            CheckError: 所有检测器都抛出异常。
        """
        start = self._next_index()
        last_error: Exception | None = None

        for offset in range(len(self._checkers)):
            checker = self._checkers[(start + offset) % len(self._checkers)]
            try:
                return await checker.check(proxy)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "%s 检测 %s 失败，切换下一个检测器：%s",
                    type(checker).__name__,
                    proxy,
                    exc,
                )

        raise CheckError(f"所有检测器均无法检测 {proxy}") from last_error
