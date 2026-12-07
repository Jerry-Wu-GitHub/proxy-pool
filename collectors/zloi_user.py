"""
zloi-user/hideip.me 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class ZloiUser(SocketFetcher):
    """
    从 zloi-user/hideip.me 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``https.txt``、``connect.txt``、
    ``socks4.txt``、``socks5.txt``），每行形如 ``ip:port:国家``。正则只提取
    ``ip:port``，国家后缀不会影响解析。``https.txt`` 与 ``connect.txt`` 是
    支持 HTTPS / CONNECT 的 HTTP 代理，按 `Scheme.HTTP` 采集。
    """

    id: ClassVar[str] = "ZLOI_USER"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "zloi-user/hideip.me/main/http.txt": (Scheme.HTTP,),
        "zloi-user/hideip.me/main/https.txt": (Scheme.HTTP,),
        "zloi-user/hideip.me/main/connect.txt": (Scheme.HTTP,),
        "zloi-user/hideip.me/main/socks4.txt": (Scheme.SOCKS4,),
        "zloi-user/hideip.me/main/socks5.txt": (Scheme.SOCKS5,),
    }
