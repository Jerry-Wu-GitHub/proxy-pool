"""
补全阶段：优先读取数据库缓存，未命中时轮询各补全服务商。
"""

from __future__ import annotations

import asyncio
import logging
import weakref
from collections.abc import Sequence
from dataclasses import replace

from ..common import get_config
from ..data_models import IpInfo
from ..db import Database, get_database
from ..enrichers import BaseEnricher, EnrichError

logger = logging.getLogger(__name__)


class EnricherPool:
    """
    补全器池：先查数据库缓存，未命中或已过期时按轮询顺序查询服务商。

    同一个 IP 的并发查询会合并为一次，避免对服务商造成瞬时压力。
    """

    def __init__(
        self,
        enrichers: Sequence[BaseEnricher],
        *,
        database: Database | None = None,
        cache_ttl: float | None = None,
    ) -> None:
        """
        Args:
            enrichers: 补全器集合，至少需要一个。
            database: 缓存数据库；缺省时使用全局单例。
            cache_ttl: `IpInfo` 缓存时长（秒）；缺省时使用配置值。
        """
        if not enrichers:
            raise ValueError("EnricherPool 至少需要一个补全器")
        self._enrichers = list(enrichers)
        self._database = database if database is not None else get_database()
        self._cache_ttl = (
            get_config().ip_info_cache_ttl if cache_ttl is None else cache_ttl
        )
        self._cursor = 0
        self._locks: weakref.WeakValueDictionary[str, asyncio.Lock] = (
            weakref.WeakValueDictionary()
        )

    @property
    def enrichers(self) -> tuple[BaseEnricher, ...]:
        """池中的补全器。"""
        return tuple(self._enrichers)

    @property
    def database(self) -> Database:
        """缓存数据库。"""
        return self._database

    def _next_index(self) -> int:
        index = self._cursor % len(self._enrichers)
        self._cursor = (index + 1) % len(self._enrichers)
        return index

    def _lock_for(self, ip: str) -> asyncio.Lock:
        lock = self._locks.get(ip)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[ip] = lock
        return lock

    async def enrich(self, ip: str) -> IpInfo:
        """
        获取 `ip` 的情报信息，优先使用缓存。

        Raises:
            EnrichError: 所有补全器都查询失败。
        """
        async with self._lock_for(ip):
            cached = await self._database.get_ip_info(
                ip,
                max_age=self._cache_ttl,
            )
            if cached is not None:
                return cached

            info = await self._query(ip)
            if info.ip != ip:
                info = replace(info, ip=ip)
            await self._database.upsert_ip_info(info)
            return info

    async def _query(self, ip: str) -> IpInfo:
        start = self._next_index()
        last_error: Exception | None = None

        for offset in range(len(self._enrichers)):
            enricher = self._enrichers[(start + offset) % len(self._enrichers)]
            try:
                return await enricher.enrich(ip)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "%s 查询 %s 失败，切换下一个补全器：%s",
                    type(enricher).__name__,
                    ip,
                    exc,
                )

        raise EnrichError(f"所有补全器均无法查询 {ip}") from last_error
