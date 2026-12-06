"""
IP 情报数据模型：地理位置、运营商、自治系统号等。
"""

import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True, slots=True)
class IpInfo:
    """
    IP情报：地理位置、ISP等。
    """
    ip: str = field(
        metadata={
            "description": "IP 地址。"
        }
    )

    country: Optional[str] = field(
        default=None,
        metadata={
            "description": "国家/地区名称。"
        }
    )

    country_code: Optional[str] = field(
        default=None,
        metadata={
            "description": "国家/地区代码（ISO 3166-1 alpha-2，如 CN、US）。"
        }
    )

    region: Optional[str] = field(
        default=None,
        metadata={
            "description": "省/州等一级行政区划（名称）。"
        }
    )

    region_code: Optional[str] = field(
        default=None,
        metadata={
            "description": "省/州等一级行政区划（代码）。"
        }
    )

    city: Optional[str] = field(
        default=None,
        metadata={
            "description": "城市名称。"
        }
    )

    zip_code: Optional[str] = field(
        default=None,
        metadata={
            "description": "邮政编码。"
        }
    )

    lat: Optional[float] = field(
        default=None,
        metadata={
            "description": "纬度。"
        }
    )

    lon: Optional[float] = field(
        default=None,
        metadata={
            "description": "经度。"
        }
    )

    carrier: Optional[str] = field(
        default=None,
        metadata={
            "description": "移动运营商。"
        }
    )

    isp: Optional[str] = field(
        default=None,
        metadata={
            "description": "固网/宽带运营商。"
        }
    )

    asn: Optional[str] = field(
        default=None,
        metadata={
            "description": "自治系统号（ASN，如 AS4134）。"
        }
    )

    updated_at: float = field(
        default_factory=time.time,
        metadata={
            "description": "信息更新时间戳（秒）。"
        }
    )
