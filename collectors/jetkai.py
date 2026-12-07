"""
jetkai/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Jetkai(SocketFetcher):
    """
    从 jetkai/proxy-list 的 GitHub 仓库采集代理。

    仓库在 ``online-proxies/txt/`` 下按协议提供纯文本列表
    （``proxies-http.txt``、``proxies-socks4.txt``、``proxies-socks5.txt``），
    每行一个 ``ip:port``，且条目会定期检测、剔除离线代理。数据源声明了
    协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "JETKAI"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 5 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 5

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "jetkai/proxy-list/main/online-proxies/txt/proxies-http.txt": (Scheme.HTTP,),
        "jetkai/proxy-list/main/online-proxies/txt/proxies-socks4.txt": (Scheme.SOCKS4,),
        "jetkai/proxy-list/main/online-proxies/txt/proxies-socks5.txt": (Scheme.SOCKS5,),
    }
