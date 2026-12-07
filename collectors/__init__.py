"""
代理采集器：从各类公开数据源获取代理列表。
"""

from .aliilapro import Aliilapro
from .base import BaseCollector
from .databay_labs import DatabayLabs
from .eight_nine_ip import EightNineIp
from .geo_node import GeoNode
from .hookzof import Hookzof
from .ip_locate import IpLocate
from .mmpx12 import Mmpx12
from .monosans import Monosans
from .proxifly import Proxifly
from .rooster_kid import RoosterKid
from .shifty_tr import ShiftyTR
from .socket_fetcher import SocketFetcher
from .sunny9577 import Sunny9577
from .the_speed_x import TheSpeedX
from .vakhov import Vakhov
from .zaeem20 import Zaeem20
from .zloi_user import ZloiUser

__all__ = [
    "Aliilapro",
    "BaseCollector",
    "DatabayLabs",
    "EightNineIp",
    "GeoNode",
    "Hookzof",
    "IpLocate",
    "Mmpx12",
    "Monosans",
    "Proxifly",
    "RoosterKid",
    "ShiftyTR",
    "SocketFetcher",
    "Sunny9577",
    "TheSpeedX",
    "Vakhov",
    "Zaeem20",
    "ZloiUser",
]
