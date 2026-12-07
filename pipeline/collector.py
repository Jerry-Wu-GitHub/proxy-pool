"""
采集阶段：并发驱动多个采集器，将代理汇入同一个异步流。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Iterable

from ..collectors import BaseCollector
from ..data_models import Proxy

logger = logging.getLogger(__name__)


DEFAULT_QUEUE_SIZE = 10000
DEFAULT_RESTART_DELAY = 5.0


async def collect(
    collectors: Iterable[BaseCollector],
    *,
    queue_size: int = DEFAULT_QUEUE_SIZE,
    restart_delay: float = DEFAULT_RESTART_DELAY,
) -> AsyncIterator[Proxy]:
    """
    并发迭代多个采集器，产出它们收集到的代理。

    每个采集器由独立任务驱动；某个采集器意外终止时，会在
    `restart_delay` 秒后重新启动，不影响其他采集器。

    Args:
        collectors: 采集器集合。
        queue_size: 内部缓冲队列容量；非正数表示不限制。
        restart_delay: 采集器任务异常退出后的重启间隔（秒）。

    Yields:
        Proxy: 任意采集器产出的代理。
    """
    collector_list = list(collectors)
    if not collector_list:
        return

    queue: asyncio.Queue[Proxy] = asyncio.Queue(maxsize=max(0, queue_size))

    async def run(collector: BaseCollector) -> None:
        while True:
            try:
                async for proxy in collector:
                    await queue.put(proxy)
                    await asyncio.sleep(0)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "%s 采集中断，%.1f 秒后重启",
                    type(collector).__name__,
                    restart_delay,
                )
                await asyncio.sleep(restart_delay)

    tasks = [
        asyncio.create_task(
            run(collector),
            name=f"collector:{type(collector).__name__}",
        )
        for collector in collector_list
    ]

    try:
        while True:
            yield await queue.get()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
