"""
TheSpeedX/PROXY-List 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class TheSpeedX(SocketFetcher):
    """
    从 TheSpeedX/PROXY-List 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``socks4.txt``、``socks5.txt``），
    每行一个 ``ip:port``。由于数据源已经声明了协议，这里只为每个 socket
    生成对应协议的 `Proxy`，无需再展开成全部协议。
    """

    id: ClassVar[str] = "THE_SPEED_X"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 5 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 5

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "TheSpeedX/PROXY-List/master/http.txt": (Scheme.HTTP,),
        "TheSpeedX/PROXY-List/master/socks4.txt": (Scheme.SOCKS4,),
        "TheSpeedX/PROXY-List/master/socks5.txt": (Scheme.SOCKS5,),
    }
