"""
配置
"""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv

from .constants import (
    DEFAULT_CHECK_CONCURRENCY,
    DEFAULT_CHECK_TIMEOUT,
    DEFAULT_DATA_DIR,
    DEFAULT_IP_INFO_CACHE_TTL,
    DEFAULT_PROXY_TTL,
)

load_dotenv(override=True)


EnvValue = TypeVar("EnvValue")

def getenv(
    name: str,
    default: EnvValue,
    convert: Callable[[str], EnvValue] | None = None,
    *,
    ignore_exception: bool = True
) -> EnvValue:
    """
    读取并转换环境变量为指定类型。

    Args:
        name: 环境变量名。
        default: 当环境变量值为 None、空字符串，或者转换失败且 ignore_exception=True 时返回。
        convert: 将非空字符串转换为目标类型的可调用对象。
        ignore_exception: 如果为 True，则在 convert 转换失败时返回 default。
    """
    value: str | None = os.getenv(name)

    # 值为 None 或 空
    if not value:
        return default

    if convert:
        # 提供了转换器，尝试转换
        try:
            return convert(value)
        except Exception:
            # 转换失败
            if ignore_exception:
                return default
            raise

    return value


def getenv_first(*names: str) -> str | None:
    """按顺序读取环境变量，返回第一个非空值。"""
    for name in names:
        value = getenv(name, None)
        if value:
            return value
    return None


def str2path(s: str) -> Path:
    """将字符串解析为绝对路径。

    Returns:
        展开 ``~`` 并解析后的绝对路径对象。
    """
    return Path(s).expanduser().resolve()


# ==== 读取环境变量 ====

_DATA_DIR: Path = getenv("DATA_DIR", DEFAULT_DATA_DIR, str2path)
_IP_INFO_CACHE_TTL: float = getenv("IP_CACHE_TTL", DEFAULT_IP_INFO_CACHE_TTL, float)
_PROXY_TTL: float = getenv("PROXY_TTL", DEFAULT_PROXY_TTL, float)
_CHECK_CONCURRENCY: int = getenv(
    "CHECK_CONCURRENCY",
    DEFAULT_CHECK_CONCURRENCY,
    int,
)
_CHECK_TIMEOUT: float = getenv("CHECK_TIMEOUT", DEFAULT_CHECK_TIMEOUT, float)


@dataclass
class Config:
    """项目全局配置。

    所有字段的默认值来自环境变量，环境变量未设置时回退到
    :mod:`constants` 中定义的常量。

    Provider 的 base_url 可通过 ``{ID}_BASE_URL`` 形式的环境变量覆盖，
    例如 ``HTTP_BIN_BASE_URL``。

    请通过 :func:`get_config` 获取全局唯一实例。
    """

    data_dir: Path = field(
        default=_DATA_DIR,
        metadata={"description": "持久化数据存放目录"}
    )

    ip_info_cache_ttl: float = field(
        default=_IP_INFO_CACHE_TTL,
        metadata={"description": "IP 信息缓存时长（秒）"}
    )

    proxy_ttl: float = field(
        default=_PROXY_TTL,
        metadata={"description": "Proxy 过期时长（秒）"}
    )

    check_concurrency: int = field(
        default=_CHECK_CONCURRENCY,
        metadata={"description": "代理检测并发数"}
    )

    check_timeout: float = field(
        default=_CHECK_TIMEOUT,
        metadata={"description": "单次检测请求的超时时间（秒）"}
    )

    socket_fetcher_base_url: str | None = field(
        default_factory=lambda: getenv("SOCKET_FETCHER_BASE_URL", None),
        metadata={"description": "SocketFetcher 的 base_url（SOCKET_FETCHER_BASE_URL）"}
    )

    eight_nine_ip_base_url: str | None = field(
        default_factory=lambda: getenv("EIGHT_NINE_IP_BASE_URL", None),
        metadata={"description": "89IP 的 base_url（EIGHT_NINE_IP_BASE_URL）"}
    )

    geo_node_base_url: str | None = field(
        default_factory=lambda: getenv("GEO_NODE_BASE_URL", None),
        metadata={"description": "GeoNode 的 base_url（GEO_NODE_BASE_URL）"}
    )

    the_speed_x_base_url: str | None = field(
        default_factory=lambda: getenv("THE_SPEED_X_BASE_URL", None),
        metadata={"description": "TheSpeedX 的 base_url（THE_SPEED_X_BASE_URL）"}
    )

    monosans_base_url: str | None = field(
        default_factory=lambda: getenv("MONOSANS_BASE_URL", None),
        metadata={"description": "monosans 的 base_url（MONOSANS_BASE_URL）"}
    )

    shifty_tr_base_url: str | None = field(
        default_factory=lambda: getenv("SHIFTY_TR_BASE_URL", None),
        metadata={"description": "ShiftyTR 的 base_url（SHIFTY_TR_BASE_URL）"}
    )

    proxifly_base_url: str | None = field(
        default_factory=lambda: getenv("PROXIFLY_BASE_URL", None),
        metadata={"description": "Proxifly 的 base_url（PROXIFLY_BASE_URL）"}
    )

    vakhov_base_url: str | None = field(
        default_factory=lambda: getenv("VAKHOV_BASE_URL", None),
        metadata={"description": "vakhov 的 base_url（VAKHOV_BASE_URL）"}
    )

    aliilapro_base_url: str | None = field(
        default_factory=lambda: getenv("ALIILAPRO_BASE_URL", None),
        metadata={"description": "ALIILAPRO 的 base_url（ALIILAPRO_BASE_URL）"}
    )

    ip_locate_base_url: str | None = field(
        default_factory=lambda: getenv("IP_LOCATE_BASE_URL", None),
        metadata={"description": "iplocate 的 base_url（IP_LOCATE_BASE_URL）"}
    )

    mmpx12_base_url: str | None = field(
        default_factory=lambda: getenv("MMPX12_BASE_URL", None),
        metadata={"description": "mmpx12 的 base_url（MMPX12_BASE_URL）"}
    )

    rooster_kid_base_url: str | None = field(
        default_factory=lambda: getenv("ROOSTER_KID_BASE_URL", None),
        metadata={"description": "RoosterKid 的 base_url（ROOSTER_KID_BASE_URL）"}
    )

    zloi_user_base_url: str | None = field(
        default_factory=lambda: getenv("ZLOI_USER_BASE_URL", None),
        metadata={"description": "ZloiUser 的 base_url（ZLOI_USER_BASE_URL）"}
    )

    databay_labs_base_url: str | None = field(
        default_factory=lambda: getenv("DATABAY_LABS_BASE_URL", None),
        metadata={"description": "DatabayLabs 的 base_url（DATABAY_LABS_BASE_URL）"}
    )

    hookzof_base_url: str | None = field(
        default_factory=lambda: getenv("HOOKZOF_BASE_URL", None),
        metadata={"description": "Hookzof 的 base_url（HOOKZOF_BASE_URL）"}
    )

    sunny_9577_base_url: str | None = field(
        default_factory=lambda: getenv("SUNNY_9577_BASE_URL", None),
        metadata={"description": "Sunny9577 的 base_url（SUNNY_9577_BASE_URL）"}
    )

    zaeem20_base_url: str | None = field(
        default_factory=lambda: getenv("ZAEEM20_BASE_URL", None),
        metadata={"description": "Zaeem20 的 base_url（ZAEEM20_BASE_URL）"}
    )

    jetkai_base_url: str | None = field(
        default_factory=lambda: getenv("JETKAI_BASE_URL", None),
        metadata={"description": "Jetkai 的 base_url（JETKAI_BASE_URL）"}
    )

    proxy4parsing_base_url: str | None = field(
        default_factory=lambda: getenv("PROXY4PARSING_BASE_URL", None),
        metadata={"description": "Proxy4Parsing 的 base_url（PROXY4PARSING_BASE_URL）"}
    )

    prxchk_base_url: str | None = field(
        default_factory=lambda: getenv("PRXCHK_BASE_URL", None),
        metadata={"description": "Prxchk 的 base_url（PRXCHK_BASE_URL）"}
    )

    b4rc0de_tm_base_url: str | None = field(
        default_factory=lambda: getenv("B4RC0DE_TM_BASE_URL", None),
        metadata={"description": "B4rc0deTm 的 base_url（B4RC0DE_TM_BASE_URL）"}
    )

    spys_me_base_url: str | None = field(
        default_factory=lambda: getenv("SPYS_ME_BASE_URL", None),
        metadata={"description": "SpysMe 的 base_url（SPYS_ME_BASE_URL）"}
    )

    proxy_space_base_url: str | None = field(
        default_factory=lambda: getenv("PROXY_SPACE_BASE_URL", None),
        metadata={"description": "ProxySpace 的 base_url（PROXY_SPACE_BASE_URL）"}
    )

    official_putuid_base_url: str | None = field(
        default_factory=lambda: getenv("OFFICIAL_PUTUID_BASE_URL", None),
        metadata={"description": "OfficialPutuid 的 base_url（OFFICIAL_PUTUID_BASE_URL）"}
    )

    anonym0us_work_1221_base_url: str | None = field(
        default_factory=lambda: getenv("ANONYM0US_WORK_1221_BASE_URL", None),
        metadata={
            "description": "Anonym0usWork1221 的 base_url（ANONYM0US_WORK_1221_BASE_URL）"
        }
    )

    proxy_list_download_base_url: str | None = field(
        default_factory=lambda: getenv("PROXY_LIST_DOWNLOAD_BASE_URL", None),
        metadata={
            "description": "ProxyListDownload 的 base_url（PROXY_LIST_DOWNLOAD_BASE_URL）"
        }
    )

    rdavydov_base_url: str | None = field(
        default_factory=lambda: getenv("RDAVYDOV_BASE_URL", None),
        metadata={"description": "Rdavydov 的 base_url（RDAVYDOV_BASE_URL）"}
    )

    proxy_scrape_base_url: str | None = field(
        default_factory=lambda: getenv("PROXY_SCRAPE_BASE_URL", None),
        metadata={"description": "ProxyScrape 的 base_url（PROXY_SCRAPE_BASE_URL）"}
    )

    elliottophellia_base_url: str | None = field(
        default_factory=lambda: getenv("ELLIOTTOPHELLIA_BASE_URL", None),
        metadata={
            "description": "Elliottophellia 的 base_url（ELLIOTTOPHELLIA_BASE_URL）"
        }
    )

    vann_dev_base_url: str | None = field(
        default_factory=lambda: getenv("VANN_DEV_BASE_URL", None),
        metadata={"description": "VannDev 的 base_url（VANN_DEV_BASE_URL）"}
    )

    argh94_base_url: str | None = field(
        default_factory=lambda: getenv("ARGH94_BASE_URL", None),
        metadata={"description": "Argh94 的 base_url（ARGH94_BASE_URL）"}
    )

    dpangestuw_base_url: str | None = field(
        default_factory=lambda: getenv("DPANGESTUW_BASE_URL", None),
        metadata={"description": "Dpangestuw 的 base_url（DPANGESTUW_BASE_URL）"}
    )

    themiralay_base_url: str | None = field(
        default_factory=lambda: getenv("THEMIRALAY_BASE_URL", None),
        metadata={"description": "Themiralay 的 base_url（THEMIRALAY_BASE_URL）"}
    )

    http_bin_base_url: str | None = field(
        default_factory=lambda: getenv("HTTP_BIN_BASE_URL", None),
        metadata={"description": "HttpBin 的 base_url（HTTP_BIN_BASE_URL）"}
    )

    ip_api_base_url: str | None = field(
        default_factory=lambda: getenv("IP_API_BASE_URL", None),
        metadata={"description": "ip-api.com 的 base_url（IP_API_BASE_URL）"}
    )

    ip2_location_base_url: str | None = field(
        default_factory=lambda: getenv_first(
            "IP2_LOCATION_BASE_URL",
            "IP_2_LOCATION_BASE_URL",
            "IP2LOCATION_BASE_URL",
        ),
        metadata={"description": "ip2location.io 的 base_url（IP2_LOCATION_BASE_URL）"}
    )

    ip_data_base_url: str | None = field(
        default_factory=lambda: getenv("IP_DATA_BASE_URL", None),
        metadata={"description": "ipdata.info 的 base_url（IP_DATA_BASE_URL）"}
    )

    def get_provider_base_url(self, provider_id: str) -> str | None:
        """
        获取指定 ID 的 Provider 的 base_url 配置。

        Args:
            provider_id: Provider 的 `id`，如 ``"HTTP_BIN"``。

        Returns:
            配置的 base_url；未配置时返回 `None`。
        """
        value = getattr(self, f"{provider_id.lower()}_base_url", None)
        return str(value) if value else None
