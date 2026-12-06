"""
Proxifly/free-proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Proxifly(SocketFetcher):
    """
    从 Proxifly/free-proxy-list 的 GitHub 仓库采集代理。

    仓库按协议分别提供列表，每行形如 ``http://ip:port`` 或
    ``socks5://ip:port``。协议前缀不会影响 socket 正则匹配，解析出的
    每个 socket 仍按所属路径声明的协议生成 `Proxy`。
    """

    id: ClassVar[str] = "PROXIFLY"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 5 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 5

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "proxifly/free-proxy-list/main/proxies/protocols/http/data.txt": (Scheme.HTTP,),
        "proxifly/free-proxy-list/main/proxies/protocols/socks4/data.txt": (Scheme.SOCKS4,),
        "proxifly/free-proxy-list/main/proxies/protocols/socks5/data.txt": (Scheme.SOCKS5,),
    }
