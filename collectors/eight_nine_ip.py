"""
89IP 免费代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class EightNineIp(SocketFetcher):
    """
    从 89IP 下载接口（tqdl.html）采集代理。

    接口返回纯文本，每行一个 ``ip:port``。该站点提供的是 HTTP 代理，
    因此只为每个 socket 生成 `Scheme.HTTP` 的 `Proxy`，避免为同一个
    socket 展开出不受支持的 SOCKS4 等无效组合。
    """

    id: ClassVar[str] = "EIGHT_NINE_IP"

    DEFAULT_BASE_URL = URL("https://www.89ip.cn/")

    # 15 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 15

    # 单次最多获取的条目数
    MAX_FETCH_NUM: ClassVar[int] = 9999

    DEFAULT_SUB_PATH: ClassVar[str] = f"tqdl.html?api=1&num={MAX_FETCH_NUM}"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.HTTP,)
