"""
Anonym0usWork1221/Free-Proxies 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Anonym0usWork1221(SocketFetcher):
    """
    从 Anonym0usWork1221/Free-Proxies 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http_proxies.txt``、``socks5_proxies.txt``），
    每行一个 ``ip:port``。数据源声明了协议，因此只为每个 socket 生成
    对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "ANONYM0US_WORK_1221"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "Anonym0usWork1221/Free-Proxies/main/proxy_files/http_proxies.txt": (Scheme.HTTP,),
        "Anonym0usWork1221/Free-Proxies/main/proxy_files/socks5_proxies.txt": (Scheme.SOCKS5,),
    }
