"""
Vann-Dev/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class VannDev(SocketFetcher):
    """
    从 Vann-Dev/proxy-list 的 GitHub 仓库采集代理。

    仓库按目标站点提供经过检测的纯文本列表（``http-tested/*.txt``、
    ``socks5-tested/*.txt``），每行一个 ``ip:port``。这里合并各目标站点的
    检测结果，同一协议下重复的 socket 会在刷新时自动去重。
    """

    id: ClassVar[str] = "VANN_DEV"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        f"Vann-Dev/proxy-list/main/proxies/http-tested/{target}.txt": (Scheme.HTTP,)
        for target in (
            "discord",
            "facebook",
            "google",
            "instagram",
            "microsoft",
            "tiktok",
            "twitter",
            "whatsapp",
            "youtube",
        )
    } | {
        f"Vann-Dev/proxy-list/main/proxies/socks5-tested/{target}.txt": (Scheme.SOCKS5,)
        for target in (
            "discord",
            "facebook",
            "google",
            "instagram",
            "microsoft",
            "tiktok",
            "twitter",
            "whatsapp",
            "youtube",
        )
    }
