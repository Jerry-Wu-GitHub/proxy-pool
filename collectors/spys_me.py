"""
spys.me 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class SpysMe(SocketFetcher):
    """
    从 spys.me 公共代理列表采集代理。

    站点按协议提供纯文本列表：``proxy.txt`` 为 HTTP 代理，``socks.txt``
    为 SOCKS5 代理。文件头部包含说明文字，正则只会提取其中的 ``ip:port``；
    数据源声明了协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "SPYS_ME"

    DEFAULT_BASE_URL = URL("https://spys.me/")

    # 15 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 15

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "proxy.txt": (Scheme.HTTP,),
        "socks.txt": (Scheme.SOCKS5,),
    }
