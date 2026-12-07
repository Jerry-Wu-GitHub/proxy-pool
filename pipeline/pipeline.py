"""
代理池管道：采集 → 检测 → 补全，并提供 `get_proxies` 查询入口。
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Sequence
from dataclasses import replace
from functools import lru_cache
from typing import Any

from ..checkers import BaseChecker, HttpBin
from ..collectors import (
    Aliilapro,
    Anonym0usWork1221,
    Argh94,
    B4rc0deTm,
    BaseCollector,
    DatabayLabs,
    Dpangestuw,
    EightNineIp,
    Elliottophellia,
    GeoNode,
    Hookzof,
    IpLocate,
    Jetkai,
    Mmpx12,
    Monosans,
    OfficialPutuid,
    Proxifly,
    Proxy4Parsing,
    ProxyListDownload,
    ProxyScrape,
    ProxySpace,
    Prxchk,
    Rdavydov,
    RoosterKid,
    ShiftyTR,
    SpysMe,
    Sunny9577,
    Themiralay,
    TheSpeedX,
    Vakhov,
    VannDev,
    Zaeem20,
    ZloiUser,
)
from ..common import get_config
from ..data_models import Proxy
from ..db import Database, get_database
from ..enrichers import BaseEnricher, Ip2Location, IpApi, IpData
from .checker import CheckerPool, CheckError
from .collector import collect
from .enricher import EnricherPool

logger = logging.getLogger(__name__)


DEFAULT_ENRICH_CONCURRENCY = 10
DEFAULT_QUEUE_SIZE = 10000
DEFAULT_RECHECK_BATCH = 200
DEFAULT_CLEANUP_INTERVAL = 300.0
DEFAULT_FAILED_RETRY_INTERVAL = 60.0
DEFAULT_RESTART_DELAY = 5.0


class ProxyPipeline:
    """
    代理池管道。

    启动后会持续运行：

    - 并发消费所有采集器；
    - 并发检测新代理，并将检测结果写入数据库；
    - 检测可用的代理进入补全阶段；
    - 定期把过期代理重新送回检测阶段；
    - 定期清理过期的 `IpInfo` 缓存。
    """

    def __init__(
        self,
        collectors: Sequence[BaseCollector] | None = None,
        checkers: Sequence[BaseChecker] | None = None,
        enrichers: Sequence[BaseEnricher] | None = None,
        database: Database | None = None,
        *,
        check_concurrency: int | None = None,
        enrich_concurrency: int = DEFAULT_ENRICH_CONCURRENCY,
        queue_size: int = DEFAULT_QUEUE_SIZE,
        recheck_batch: int = DEFAULT_RECHECK_BATCH,
        cleanup_interval: float = DEFAULT_CLEANUP_INTERVAL,
    ) -> None:
        """
        Args:
            collectors: 采集器集合；缺省时使用内置采集器。
            checkers: 检测器集合；缺省时使用内置检测器。
            enrichers: 补全器集合；缺省时使用内置补全器。
            database: 数据库；缺省时使用全局单例。
            check_concurrency: 检测并发数；缺省时使用配置项
                `CHECK_CONCURRENCY`（默认 200）。
            enrich_concurrency: 补全并发数。
            queue_size: 检测队列与补全队列的容量。
            recheck_batch: 每轮最多重新检测的过期代理数。
            cleanup_interval: 清理过期 IP 情报的间隔（秒）。
        """
        config = get_config()

        if check_concurrency is None:
            check_concurrency = config.check_concurrency

        if check_concurrency <= 0:
            raise ValueError("check_concurrency 必须大于 0")
        if enrich_concurrency <= 0:
            raise ValueError("enrich_concurrency 必须大于 0")
        if queue_size <= 0:
            raise ValueError("queue_size 必须大于 0")
        if recheck_batch <= 0:
            raise ValueError("recheck_batch 必须大于 0")
        if cleanup_interval <= 0:
            raise ValueError("cleanup_interval 必须大于 0")

        self._collectors = (
            list(collectors) if collectors is not None else self._default_collectors()
        )
        self._checker_pool = CheckerPool(
            checkers if checkers is not None else self._default_checkers()
        )

        self._database = database if database is not None else get_database()
        self._enricher_pool = EnricherPool(
            enrichers if enrichers is not None else self._default_enrichers(),
            database=self._database,
        )

        self._proxy_ttl = config.proxy_ttl
        self._ip_info_ttl = config.ip_info_cache_ttl

        self._check_concurrency = check_concurrency
        self._enrich_concurrency = enrich_concurrency
        self._queue_size = queue_size
        self._recheck_batch = recheck_batch
        self._cleanup_interval = cleanup_interval

        self._check_queue: asyncio.Queue[Proxy] | None = None
        self._enrich_queue: asyncio.Queue[Proxy] | None = None
        self._pending_check: set[Proxy] = set()
        self._next_check_at: dict[Proxy, float] = {}

        self._tasks: list[asyncio.Task[None]] = []
        self._running = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._start_lock: asyncio.Lock | None = None
        self._start_lock_loop: asyncio.AbstractEventLoop | None = None

    @staticmethod
    def _default_collectors() -> list[BaseCollector]:
        return [
            EightNineIp(),
            GeoNode(),
            TheSpeedX(),
            Monosans(),
            ShiftyTR(),
            Proxifly(),
            Vakhov(),
            Aliilapro(),
            IpLocate(),
            Mmpx12(),
            RoosterKid(),
            ZloiUser(),
            DatabayLabs(),
            Hookzof(),
            Sunny9577(),
            Zaeem20(),
            Jetkai(),
            Proxy4Parsing(),
            Prxchk(),
            B4rc0deTm(),
            SpysMe(),
            ProxySpace(),
            OfficialPutuid(),
            Anonym0usWork1221(),
            ProxyListDownload(),
            Rdavydov(),
            ProxyScrape(),
            Elliottophellia(),
            VannDev(),
            Argh94(),
            Dpangestuw(),
            Themiralay(),
        ]

    @staticmethod
    def _default_checkers() -> list[BaseChecker]:
        return [HttpBin()]

    @staticmethod
    def _default_enrichers() -> list[BaseEnricher]:
        return [IpApi(), Ip2Location(), IpData()]

    @property
    def database(self) -> Database:
        """管道使用的数据库。"""
        return self._database

    @property
    def collectors(self) -> tuple[BaseCollector, ...]:
        """管道使用的采集器。"""
        return tuple(self._collectors)

    @property
    def checkers(self) -> tuple[BaseChecker, ...]:
        """管道使用的检测器。"""
        return self._checker_pool.checkers

    @property
    def enrichers(self) -> tuple[BaseEnricher, ...]:
        """管道使用的补全器。"""
        return self._enricher_pool.enrichers

    @property
    def running(self) -> bool:
        """管道是否正在运行。"""
        return self._running

    @property
    def recheck_interval(self) -> float:
        """过期代理重新检测的轮询间隔（秒）。"""
        return max(1.0, min(self._proxy_ttl / 4, 60.0))

    async def start(self) -> None:
        """启动后台任务；重复调用无副作用。"""
        loop = asyncio.get_running_loop()
        if self._start_lock is None or self._start_lock_loop is not loop:
            self._start_lock = asyncio.Lock()
            self._start_lock_loop = loop

        async with self._start_lock:
            if self._running and self._loop is loop:
                return

            # 上一个事件循环已经关闭，旧任务无法再管理，直接丢弃
            if self._running:
                self._running = False
                self._tasks.clear()

            self._check_queue = asyncio.Queue(maxsize=self._queue_size)
            self._enrich_queue = asyncio.Queue(maxsize=self._queue_size)
            self._pending_check.clear()
            self._next_check_at.clear()
            await self._database.initialize()

            tasks: list[asyncio.Task[None]] = []
            if self._collectors:
                tasks.append(
                    asyncio.create_task(
                        self._run_collection(),
                        name="proxy-pipeline:collection",
                    )
                )
            for index in range(self._check_concurrency):
                tasks.append(
                    asyncio.create_task(
                        self._run_check_worker(),
                        name=f"proxy-pipeline:check:{index}",
                    )
                )
            for index in range(self._enrich_concurrency):
                tasks.append(
                    asyncio.create_task(
                        self._run_enrich_worker(),
                        name=f"proxy-pipeline:enrich:{index}",
                    )
                )
            tasks.append(
                asyncio.create_task(
                    self._run_recheck_loop(),
                    name="proxy-pipeline:recheck",
                )
            )
            tasks.append(
                asyncio.create_task(
                    self._run_cleanup_loop(),
                    name="proxy-pipeline:cleanup",
                )
            )

            self._tasks = tasks
            self._loop = loop
            self._running = True
            logger.info(
                "代理池管道已启动：%d 个采集器，%d 检测并发，%d 补全并发",
                len(self._collectors),
                self._check_concurrency,
                self._enrich_concurrency,
            )

    async def stop(self) -> None:
        """停止后台任务。"""
        if not self._running:
            return

        loop = asyncio.get_running_loop()
        owning_loop = self._loop
        self._running = False
        tasks, self._tasks = self._tasks, []
        self._loop = None

        if owning_loop is not None and owning_loop is not loop:
            # 任务属于其他事件循环（通常已关闭），无法在此处等待
            return

        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("代理池管道已停止")

    async def aclose(self) -> None:
        """停止管道并关闭连接。"""
        await self.stop()

        providers: list[Any] = [
            *self._collectors,
            *self._checker_pool.checkers,
            *self._enricher_pool.enrichers,
        ]
        seen: set[int] = set()
        for provider in providers:
            if id(provider) in seen:
                continue
            seen.add(id(provider))
            try:
                await provider.aclose()
            except Exception:
                logger.debug(
                    "关闭 %s 失败",
                    type(provider).__name__,
                    exc_info=True,
                )

        await self._database.close()

    async def _run_collection(self) -> None:
        while True:
            try:
                async for proxy in collect(
                    self._collectors,
                    queue_size=self._queue_size,
                ):
                    await self._enqueue_for_check(proxy)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "采集流程异常，%.1f 秒后重启",
                    DEFAULT_RESTART_DELAY,
                )
            await asyncio.sleep(DEFAULT_RESTART_DELAY)

    async def _run_check_worker(self) -> None:
        queue = self._check_queue
        enrich_queue = self._enrich_queue
        if queue is None or enrich_queue is None:
            return

        while True:
            proxy = await queue.get()
            status = None
            try:
                try:
                    status = await self._checker_pool.check(proxy)
                except CheckError:
                    logger.warning("所有检测器均无法检测 %s，稍后重试", proxy)
                    continue

                checked = replace(proxy, status=status)
                await self._database.save_proxy(checked)
                if status.usable:
                    await enrich_queue.put(checked)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("处理代理 %s 时出错", proxy)
            finally:
                queue.task_done()
                self._pending_check.discard(proxy)

                now = time.monotonic()
                ttl = (
                    self._proxy_ttl
                    if status is not None
                    else min(self._proxy_ttl, DEFAULT_FAILED_RETRY_INTERVAL)
                )
                self._next_check_at[proxy] = now + ttl

    async def _run_enrich_worker(self) -> None:
        queue = self._enrich_queue
        if queue is None:
            return

        while True:
            proxy = await queue.get()
            try:
                await self._enricher_pool.enrich(proxy.host)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning("补全 %s 的情报失败", proxy, exc_info=True)
            finally:
                queue.task_done()

    async def _run_recheck_loop(self) -> None:
        while True:
            try:
                expired = await self._database.get_expired_proxies(
                    self._proxy_ttl,
                    limit=self._recheck_batch,
                )
                for proxy in expired:
                    await self._enqueue_for_check(proxy, force=True)
                self._prune_schedule()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("重新检测过期代理时出错")
            await asyncio.sleep(self.recheck_interval)

    async def _run_cleanup_loop(self) -> None:
        while True:
            try:
                await self._database.delete_expired_ip_info(self._ip_info_ttl)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("清理过期 IP 情报时出错")
            await asyncio.sleep(self._cleanup_interval)

    async def _enqueue_for_check(
        self,
        proxy: Proxy,
        *,
        force: bool = False,
    ) -> None:
        """
        将代理加入检测队列。

        `force=True` 时忽略缓存中的下次检测时间，用于处理已过期代理。
        """
        if proxy in self._pending_check:
            return
        if not force:
            next_at = self._next_check_at.get(proxy)
            if next_at is not None and time.monotonic() < next_at:
                return

        queue = self._check_queue
        if queue is None:
            return

        self._pending_check.add(proxy)
        try:
            await queue.put(proxy)
        except BaseException:
            self._pending_check.discard(proxy)
            raise

    def _prune_schedule(self) -> None:
        cutoff = time.monotonic() - max(self._proxy_ttl * 2, 60.0)
        stale = [
            proxy for proxy, next_at in self._next_check_at.items() if next_at < cutoff
        ]
        for proxy in stale:
            self._next_check_at.pop(proxy, None)

    async def get_proxies(
        self,
        limit: int | None = None,
        *,
        sort_by: str | None = None,
        descending: bool = False,
        **filters: Any,
    ) -> list[Proxy]:
        """
        查询池中当前可用的代理。

        参数与模块级 `get_proxies` 一致。
        """
        return await self._database.query_proxies(
            limit=limit,
            sort_by=sort_by,
            descending=descending,
            **filters,
        )


@lru_cache(maxsize=1)
def get_pipeline() -> ProxyPipeline:
    """
    获取全局唯一的 `ProxyPipeline` 单例对象。
    """
    return ProxyPipeline()


async def get_proxies(
    limit: int | None = None,
    *,
    sort_by: str | None = None,
    descending: bool = False,
    auto_start: bool = True,
    **filters: Any,
) -> list[Proxy]:
    """
    获取代理池中当前可用的代理。

    Args:
        limit: 至多返回的数量；`None` 表示返回全部符合条件的代理。
        sort_by: 排序字段，支持：

            - ``response_time`` / ``latency``：响应时间；
            - ``alive_time`` / ``lifetime``：存活时长；
            - ``anonymity``：匿名等级（elite > anonymous > transparent）。
        descending: 是否逆序。`False` 为正序。
        auto_start: 是否自动启动全局管道。
        filters: 筛选字段，例如 ``schemes=["http", "https"]``。
            支持 scheme、host、ip、port、anonymity、reachable、usable、
            country、country_code、region、region_code、city、zip_code、
            isp、carrier、asn（含常用复数别名）。

    Returns:
        list[Proxy]: 已关联检测状态与 `IpInfo` 的代理列表。
    """
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)):
        raise TypeError("limit 必须是 int 或 None")

    pipeline = get_pipeline()
    if auto_start:
        await pipeline.start()
    return await pipeline.get_proxies(
        limit=limit,
        sort_by=sort_by,
        descending=descending,
        **filters,
    )


async def start() -> ProxyPipeline:
    """启动全局管道并返回它。"""
    pipeline = get_pipeline()
    await pipeline.start()
    return pipeline


async def stop() -> None:
    """停止全局管道。"""
    await get_pipeline().stop()


async def shutdown() -> None:
    """停止全局管道并释放连接。"""
    await get_pipeline().aclose()
