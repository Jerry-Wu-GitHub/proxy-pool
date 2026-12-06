"""
代理采集器：从各类公开数据源获取代理列表。
"""

from .base import BaseCollector
from .eight_nine_ip import EightNineIp
from .geo_node import GeoNode
from .monosans import Monosans
from .proxifly import Proxifly
from .shifty_tr import ShiftyTR
from .socket_fetcher import SocketFetcher
from .the_speed_x import TheSpeedX
from .vakhov import Vakhov

__all__ = [
    "BaseCollector",
    "EightNineIp",
    "GeoNode",
    "Monosans",
    "Proxifly",
    "ShiftyTR",
    "SocketFetcher",
    "TheSpeedX",
    "Vakhov",
]
