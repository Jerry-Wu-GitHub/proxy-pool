"""
prxchk/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Prxchk(SocketFetcher):
    """
    从 prxchk/proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``socks4.txt``、``socks5.txt``），
    每行一个 ``ip:port``。列表更新频繁、条目较少但存活率较高。数据源声明了
    协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "PRXCHK"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 5 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 5

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "prxchk/proxy-list/main/http.txt": (Scheme.HTTP,),
        "prxchk/proxy-list/main/socks4.txt": (Scheme.SOCKS4,),
        "prxchk/proxy-list/main/socks5.txt": (Scheme.SOCKS5,),
    }
