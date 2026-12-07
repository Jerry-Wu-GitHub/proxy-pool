"""
proxy-list.download 代理列表接口采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class ProxyListDownload(SocketFetcher):
    """
    从 proxy-list.download 的下载接口采集代理。

    接口按协议提供纯文本列表（``api/v1/get?type=http``、
    ``api/v1/get?type=socks5``），每行一个 ``ip:port``。数据源声明了协议，
    因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "PROXY_LIST_DOWNLOAD"

    DEFAULT_BASE_URL = URL("https://www.proxy-list.download/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "api/v1/get?type=http": (Scheme.HTTP,),
        "api/v1/get?type=socks5": (Scheme.SOCKS5,),
    }
