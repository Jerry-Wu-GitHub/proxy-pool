"""
vakhov/fresh-proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Vakhov(SocketFetcher):
    """
    从 vakhov/fresh-proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``socks4.txt``、``socks5.txt``），
    每行一个 ``ip:port``。数据源声明了协议，因此只为每个 socket 生成
    对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "VAKHOV"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "vakhov/fresh-proxy-list/master/http.txt": (Scheme.HTTP,),
        "vakhov/fresh-proxy-list/master/socks4.txt": (Scheme.SOCKS4,),
        "vakhov/fresh-proxy-list/master/socks5.txt": (Scheme.SOCKS5,),
    }
