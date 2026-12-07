"""
iplocate/free-proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class IpLocate(SocketFetcher):
    """
    从 iplocate/free-proxy-list 的 GitHub 仓库采集代理。

    仓库在 ``protocols/`` 下按协议提供纯文本列表（``http.txt``、
    ``socks4.txt``、``socks5.txt``），每行一个 ``ip:port``。数据源声明了
    协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "IP_LOCATE"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "iplocate/free-proxy-list/main/protocols/http.txt": (Scheme.HTTP,),
        "iplocate/free-proxy-list/main/protocols/socks4.txt": (Scheme.SOCKS4,),
        "iplocate/free-proxy-list/main/protocols/socks5.txt": (Scheme.SOCKS5,),
    }
