"""
officialputuid/KangProxy 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class OfficialPutuid(SocketFetcher):
    """
    从 officialputuid/KangProxy 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http/http.txt``、``https/https.txt``、
    ``socks5/socks5.txt``），每行一个 ``ip:port``。``https.txt`` 是支持
    HTTPS 目标的 HTTP 代理，按 `Scheme.HTTP` 采集。
    """

    id: ClassVar[str] = "OFFICIAL_PUTUID"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "officialputuid/KangProxy/main/http/http.txt": (Scheme.HTTP,),
        "officialputuid/KangProxy/main/https/https.txt": (Scheme.HTTP,),
        "officialputuid/KangProxy/main/socks5/socks5.txt": (Scheme.SOCKS5,),
    }
