"""
SQLite 持久化：IP 情报缓存与代理状态存储。
"""

from __future__ import annotations

import asyncio
import atexit
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Self

import aiosqlite

from ..common import get_config
from ..data_models import Anonymity, IpInfo, Proxy, ProxyStatus, Scheme

logger = logging.getLogger(__name__)


DEFAULT_DB_NAME = "proxy-pool.db"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS ip_info (
    ip TEXT PRIMARY KEY,
    country TEXT,
    country_code TEXT,
    region TEXT,
    region_code TEXT,
    city TEXT,
    zip_code TEXT,
    lat REAL,
    lon REAL,
    carrier TEXT,
    isp TEXT,
    asn TEXT,
    updated_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ip_info_updated_at
    ON ip_info(updated_at);

CREATE TABLE IF NOT EXISTS proxies (
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    scheme TEXT NOT NULL,
    reachable INTEGER NOT NULL,
    usable INTEGER NOT NULL,
    response_time_ms REAL,
    anonymity_level TEXT,
    checked_at REAL NOT NULL,
    first_seen_at REAL,
    last_seen_at REAL,
    PRIMARY KEY (host, port, scheme)
);

CREATE INDEX IF NOT EXISTS idx_proxies_checked_at
    ON proxies(checked_at);

CREATE INDEX IF NOT EXISTS idx_proxies_usable
    ON proxies(usable, checked_at);
"""


_SAVE_PROXY_SQL = """
INSERT INTO proxies (
    host,
    port,
    scheme,
    reachable,
    usable,
    response_time_ms,
    anonymity_level,
    checked_at,
    first_seen_at,
    last_seen_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(host, port, scheme) DO UPDATE SET
    reachable = excluded.reachable,
    usable = excluded.usable,
    response_time_ms = excluded.response_time_ms,
    anonymity_level = excluded.anonymity_level,
    checked_at = excluded.checked_at,
    first_seen_at = CASE
        WHEN excluded.usable THEN COALESCE(proxies.first_seen_at, excluded.checked_at)
        ELSE NULL
    END,
    last_seen_at = CASE
        WHEN excluded.usable THEN excluded.checked_at
        ELSE NULL
    END
"""


_SAVE_IP_INFO_SQL = """
INSERT INTO ip_info (
    ip,
    country,
    country_code,
    region,
    region_code,
    city,
    zip_code,
    lat,
    lon,
    carrier,
    isp,
    asn,
    updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(ip) DO UPDATE SET
    country = excluded.country,
    country_code = excluded.country_code,
    region = excluded.region,
    region_code = excluded.region_code,
    city = excluded.city,
    zip_code = excluded.zip_code,
    lat = excluded.lat,
    lon = excluded.lon,
    carrier = excluded.carrier,
    isp = excluded.isp,
    asn = excluded.asn,
    updated_at = excluded.updated_at
"""


_PROXY_COLUMNS = (
    "p.host, p.port, p.scheme, p.reachable, p.usable, "
    "p.response_time_ms, p.anonymity_level, p.checked_at, "
    "p.first_seen_at, p.last_seen_at"
)


_IP_INFO_COLUMNS = (
    "i.ip AS info_ip, i.country, i.country_code, i.region, "
    "i.region_code, i.city, i.zip_code, i.lat, i.lon, i.carrier, "
    "i.isp, i.asn, i.updated_at AS info_updated_at"
)


_FILTER_COLUMNS: dict[str, tuple[str, str]] = {
    "scheme": ("p.scheme", "scheme"),
    "host": ("p.host", "text"),
    "ip": ("i.ip", "text"),
    "port": ("p.port", "int"),
    "anonymity": ("p.anonymity_level", "anonymity"),
    "reachable": ("p.reachable", "bool"),
    "usable": ("p.usable", "bool"),
    "country": ("i.country", "text"),
    "country_code": ("i.country_code", "text"),
    "region": ("i.region", "text"),
    "region_code": ("i.region_code", "text"),
    "city": ("i.city", "text"),
    "zip_code": ("i.zip_code", "text"),
    "isp": ("i.isp", "text"),
    "carrier": ("i.carrier", "text"),
    "asn": ("i.asn", "text"),
}


_FILTER_ALIASES: dict[str, str] = {
    "schemes": "scheme",
    "hosts": "host",
    "ips": "ip",
    "ports": "port",
    "anonymity_level": "anonymity",
    "anonymity_levels": "anonymity",
    "countries": "country",
    "country_codes": "country_code",
    "regions": "region",
    "region_codes": "region_code",
    "cities": "city",
    "zip": "zip_code",
    "zips": "zip_code",
    "zip_codes": "zip_code",
    "isps": "isp",
    "carriers": "carrier",
    "asns": "asn",
}


_SORT_COLUMNS: dict[str, str] = {
    "response_time": "p.response_time_ms",
    "response_time_ms": "p.response_time_ms",
    "latency": "p.response_time_ms",
    # 存活时长：从首次检测成功至今
    "alive_time": "(CAST(strftime('%s', 'now') AS REAL) - p.first_seen_at)",
    "alive_duration": "(CAST(strftime('%s', 'now') AS REAL) - p.first_seen_at)",
    "survival_time": "(CAST(strftime('%s', 'now') AS REAL) - p.first_seen_at)",
    "lifetime": "(CAST(strftime('%s', 'now') AS REAL) - p.first_seen_at)",
    # 匿名等级：elite > anonymous > transparent
    "anonymity": (
        "CASE p.anonymity_level "
        "WHEN 'elite' THEN 3 "
        "WHEN 'anonymous' THEN 2 "
        "WHEN 'transparent' THEN 1 "
        "END"
    ),
    "anonymity_level": (
        "CASE p.anonymity_level "
        "WHEN 'elite' THEN 3 "
        "WHEN 'anonymous' THEN 2 "
        "WHEN 'transparent' THEN 1 "
        "END"
    ),
    "checked_at": "p.checked_at",
    "first_seen_at": "p.first_seen_at",
    "last_seen_at": "p.last_seen_at",
    "host": "p.host",
    "port": "p.port",
}


def _normalize_filter_key(key: str) -> str:
    normalized = key.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _FILTER_ALIASES.get(normalized, normalized)
    if normalized not in _FILTER_COLUMNS:
        allowed = ", ".join(sorted(_FILTER_COLUMNS))
        raise ValueError(f"不支持的筛选字段：{key!r}；可用字段：{allowed}")
    return normalized


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, (str, bytes)):
        return [value]
    if isinstance(value, Iterable):
        return list(value)
    return [value]


def _coerce_bool(value: Any) -> int:
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "y", "on"}:
            return 1
        if normalized in {"0", "false", "no", "n", "off"}:
            return 0
        raise ValueError(f"无法解析为布尔值：{value!r}")
    return int(bool(value))


def _stop_connection_at_exit(conn: aiosqlite.Connection) -> None:
    """进程退出时停止 aiosqlite 的后台线程，避免阻塞解释器退出。"""
    try:
        conn.stop()
    except Exception:
        logger.debug("停止数据库连接失败", exc_info=True)


def _coerce_filter_value(kind: str, value: Any) -> Any:
    if value is None:
        return None
    if kind == "text":
        return str(value)
    if kind == "scheme":
        if isinstance(value, str):
            value = value.strip().lower()
        return Scheme(value).value
    if kind == "anonymity":
        if isinstance(value, str):
            value = value.strip().lower()
        return Anonymity(value).value
    if kind == "int":
        return int(value)
    if kind == "bool":
        return _coerce_bool(value)
    raise AssertionError(f"未知的筛选类型：{kind}")


class Database:
    """
    代理池的 SQLite 数据库。

    同一个对象可以安全地在多个协程间共享；连接会在首次使用时惰性建立。
    跨事件循环复用时，会丢弃旧连接并重新建立。
    """

    def __init__(self, path: str | Path) -> None:
        """
        Args:
            path: 数据库文件路径。
        """
        self.path = Path(path)
        self._conn: aiosqlite.Connection | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._connect_lock: asyncio.Lock | None = None
        self._write_lock: asyncio.Lock | None = None
        self._lock_loop: asyncio.AbstractEventLoop | None = None

    async def _connection(self) -> aiosqlite.Connection:
        loop = asyncio.get_running_loop()
        if self._connect_lock is None or self._lock_loop is not loop:
            self._connect_lock = asyncio.Lock()
            self._write_lock = asyncio.Lock()
            self._lock_loop = loop

        async with self._connect_lock:
            if self._conn is not None and self._loop is loop:
                return self._conn

            if self._conn is not None:
                try:
                    await self._conn.close()
                except Exception:
                    logger.debug("关闭旧数据库连接失败", exc_info=True)
                self._conn = None

            self.path.parent.mkdir(parents=True, exist_ok=True)
            pending_conn = aiosqlite.connect(self.path)

            # aiosqlite 的工作线程默认不是守护线程；若调用方忘记关闭连接，
            # 解释器会在退出时一直等待它。在线程启动前标记为守护线程。
            worker_thread = getattr(pending_conn, "_thread", None)
            if worker_thread is not None:
                worker_thread.daemon = True

            conn = await pending_conn
            conn.row_factory = aiosqlite.Row

            async with conn.execute("PRAGMA journal_mode=WAL") as cursor:
                await cursor.fetchone()
            await conn.execute("PRAGMA synchronous=NORMAL")
            await conn.execute("PRAGMA busy_timeout=5000")
            await conn.executescript(_SCHEMA)
            await conn.commit()
            atexit.register(_stop_connection_at_exit, conn)

            self._conn = conn
            self._loop = loop
            return conn

    async def initialize(self) -> None:
        """建立连接并确保表结构存在。"""
        await self._connection()

    async def close(self) -> None:
        """关闭数据库连接。"""
        conn = self._conn
        self._conn = None
        self._loop = None
        if conn is not None:
            await conn.close()

    async def __aenter__(self) -> Self:
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    @staticmethod
    def _proxy_values(proxy: Proxy) -> tuple[Any, ...]:
        if proxy.status is None:
            raise ValueError(f"保存代理前必须先设置 status：{proxy}")
        status = proxy.status
        usable = int(status.usable)
        anonymity = (
            status.anonymity_level.value if status.anonymity_level is not None else None
        )
        seen_at = status.checked_at if usable else None
        return (
            proxy.host,
            proxy.port,
            proxy.scheme.value,
            int(status.reachable),
            usable,
            status.response_time_ms,
            anonymity,
            status.checked_at,
            seen_at,
            seen_at,
        )

    async def save_proxy(self, proxy: Proxy) -> None:
        """写入或更新一个代理及其检测状态。"""
        await self.save_proxies([proxy])

    async def save_proxies(self, proxies: Sequence[Proxy]) -> None:
        """
        批量写入或更新代理及其检测状态。

        只有检测成功的代理才会累计 `first_seen_at` / `last_seen_at`；
        检测失败的代理会重置存活计时。
        """
        rows = [self._proxy_values(proxy) for proxy in proxies]
        if not rows:
            return

        conn = await self._connection()
        async with self._write_lock:  # type: ignore[union-attr]
            await conn.executemany(_SAVE_PROXY_SQL, rows)
            await conn.commit()

    async def get_expired_proxies(
        self,
        ttl: float,
        limit: int | None = None,
    ) -> list[Proxy]:
        """
        读取检测时间已经超过 `ttl` 的代理，供重新检测。

        Args:
            ttl: 代理状态的有效期（秒）。
            limit: 单次最多返回的数量。
        """
        cutoff = time.time() - ttl
        sql = (
            f"SELECT {_PROXY_COLUMNS} FROM proxies AS p "
            "WHERE p.checked_at <= ? "
            "ORDER BY p.checked_at ASC"
        )
        params: list[Any] = [cutoff]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
        return [self._proxy_from_row(row) for row in rows]

    async def query_proxies(
        self,
        limit: int | None = None,
        *,
        sort_by: str | None = None,
        descending: bool = False,
        **filters: Any,
    ) -> list[Proxy]:
        """
        查询代理，并关联已缓存的 `IpInfo`。

        Args:
            limit: 最多返回的数量；`None` 表示不限制。
            sort_by: 排序字段，支持 ``response_time``、``alive_time``、
                ``anonymity`` 等。
            descending: 是否逆序。
            filters: 筛选字段，例如 ``schemes=["http", "https"]``。
        """
        if limit is not None and limit < 0:
            raise ValueError("limit 不能为负数")

        filters.setdefault("usable", True)
        where_sql, params = self._build_where(filters)
        order_sql = self._build_order(sort_by, descending)

        sql = (
            f"SELECT {_PROXY_COLUMNS}, {_IP_INFO_COLUMNS} "
            "FROM proxies AS p "
            "LEFT JOIN ip_info AS i ON i.ip = p.host"
        )
        if where_sql:
            sql += f" WHERE {where_sql}"
        sql += f" {order_sql}"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        conn = await self._connection()
        async with conn.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
        return [self._proxy_with_metadata_from_row(row) for row in rows]

    @classmethod
    def _build_where(
        cls,
        filters: Mapping[str, Any],
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        for raw_key, raw_value in filters.items():
            key = _normalize_filter_key(raw_key)
            expression, kind = _FILTER_COLUMNS[key]
            values = _as_list(raw_value)
            if not values:
                clauses.append("0")
                continue

            coerced = [_coerce_filter_value(kind, value) for value in values]
            non_null = [value for value in coerced if value is not None]
            parts: list[str] = []

            if non_null:
                placeholders = ", ".join("?" for _ in non_null)
                suffix = (
                    " COLLATE NOCASE" if kind in {"text", "scheme", "anonymity"} else ""
                )
                parts.append(f"{expression}{suffix} IN ({placeholders})")
                params.extend(non_null)
            if len(non_null) != len(coerced):
                parts.append(f"{expression} IS NULL")

            clauses.append(f"({' OR '.join(parts)})")

        return " AND ".join(clauses), params

    @classmethod
    def _build_order(cls, sort_by: str | None, descending: bool) -> str:
        if sort_by is None:
            return "ORDER BY p.checked_at DESC, p.host ASC, p.port ASC, p.scheme ASC"

        key = sort_by.strip().lower().replace("-", "_").replace(" ", "_")
        expression = _SORT_COLUMNS.get(key)
        if expression is None:
            allowed = ", ".join(sorted(_SORT_COLUMNS))
            raise ValueError(f"不支持的排序字段：{sort_by!r}；可用字段：{allowed}")

        direction = "DESC" if descending else "ASC"
        return (
            f"ORDER BY ({expression}) IS NULL ASC, {expression} {direction}, "
            "p.host ASC, p.port ASC, p.scheme ASC"
        )

    @staticmethod
    def _proxy_status_from_row(row: aiosqlite.Row) -> ProxyStatus:
        anonymity_value = row["anonymity_level"]
        try:
            anonymity = Anonymity(anonymity_value) if anonymity_value else None
        except ValueError:
            anonymity = None

        return ProxyStatus(
            reachable=bool(row["reachable"]),
            usable=bool(row["usable"]),
            response_time_ms=row["response_time_ms"],
            anonymity_level=anonymity,
            checked_at=row["checked_at"],
        )

    @classmethod
    def _proxy_from_row(cls, row: aiosqlite.Row) -> Proxy:
        return Proxy(
            host=row["host"],
            port=row["port"],
            scheme=Scheme(row["scheme"]),
            status=cls._proxy_status_from_row(row),
        )

    @classmethod
    def _proxy_with_metadata_from_row(cls, row: aiosqlite.Row) -> Proxy:
        proxy = cls._proxy_from_row(row)

        metadata = None
        if row["info_ip"] is not None:
            metadata = IpInfo(
                ip=row["info_ip"],
                country=row["country"],
                country_code=row["country_code"],
                region=row["region"],
                region_code=row["region_code"],
                city=row["city"],
                zip_code=row["zip_code"],
                lat=row["lat"],
                lon=row["lon"],
                carrier=row["carrier"],
                isp=row["isp"],
                asn=row["asn"],
                updated_at=row["info_updated_at"],
            )

        return replace(proxy, metadata=metadata)

    async def upsert_ip_info(self, info: IpInfo) -> None:
        """写入或更新一条 IP 情报。"""
        values = (
            info.ip,
            info.country,
            info.country_code,
            info.region,
            info.region_code,
            info.city,
            info.zip_code,
            info.lat,
            info.lon,
            info.carrier,
            info.isp,
            info.asn,
            info.updated_at,
        )

        conn = await self._connection()
        async with self._write_lock:  # type: ignore[union-attr]
            await conn.execute(_SAVE_IP_INFO_SQL, values)
            await conn.commit()

    async def get_ip_info(
        self,
        ip: str,
        max_age: float | None = None,
    ) -> IpInfo | None:
        """
        读取 IP 情报。

        Args:
            ip: IP 地址。
            max_age: 最大缓存时长（秒）；超过时视为未命中。
                `None` 表示不检查是否过期。
        """
        conn = await self._connection()
        async with conn.execute(
            "SELECT * FROM ip_info WHERE ip = ?",
            (ip,),
        ) as cursor:
            row = await cursor.fetchone()

        if row is None:
            return None
        if max_age is not None and time.time() - row["updated_at"] > max_age:
            return None

        return IpInfo(
            ip=row["ip"],
            country=row["country"],
            country_code=row["country_code"],
            region=row["region"],
            region_code=row["region_code"],
            city=row["city"],
            zip_code=row["zip_code"],
            lat=row["lat"],
            lon=row["lon"],
            carrier=row["carrier"],
            isp=row["isp"],
            asn=row["asn"],
            updated_at=row["updated_at"],
        )

    async def delete_expired_ip_info(self, ttl: float) -> int:
        """
        删除更新时间超过 `ttl` 的 IP 情报。

        Returns:
            删除的行数。
        """
        cutoff = time.time() - ttl
        conn = await self._connection()
        async with self._write_lock:  # type: ignore[union-attr]
            cursor = await conn.execute(
                "DELETE FROM ip_info WHERE updated_at <= ?",
                (cutoff,),
            )
            rowcount = cursor.rowcount
            await cursor.close()
            await conn.commit()
        return rowcount


@lru_cache(maxsize=1)
def get_database() -> Database:
    """
    获取全局唯一的 Database 单例对象。
    """
    config = get_config()
    return Database(config.data_dir / DEFAULT_DB_NAME)
