"""
基于 ip-api.com 的 IP 情报补全器。
"""

from typing import ClassVar, override

from yarl import URL

from ..data_models import IpInfo
from .base import BaseEnricher, EnrichError, normalize_asn


class IpApi(BaseEnricher):
    """
    借助 ip-api.com 查询 IP 的地理位置、ISP 与 ASN 信息。

    注意：免费接口仅支持 HTTP，且有频率限制（约 45 次/分钟），
    超限时数据源会返回 `status == "fail"`。
    """

    id: ClassVar[str] = "IP_API"

    DEFAULT_BASE_URL = URL("http://ip-api.com/")

    @override
    async def enrich(self, ip: str) -> IpInfo:
        """
        查询 `ip` 的情报信息。

        Args:
            ip: 待查询的 IP 地址。

        Returns:
            IpInfo: 该 IP 的地理位置、运营商与自治系统号等信息。

        Raises:
            EnrichError: 数据源返回失败状态或响应结构不符合预期。
            httpx.HTTPError: 网络请求失败或响应状态码非 2xx。
        """
        response = await self.request(
            method="GET",
            subpath=f"json/{ip}"
        )
        # 非 2xx 响应（如限流、服务端错误）直接交给调用方处理
        response.raise_for_status()

        # 数据源异常时可能返回 HTML 等非 JSON 内容，需要防御性解析
        try:
            data = response.json()
        except ValueError as exc:
            raise EnrichError(f"ip-api 返回了无法解析的响应：{ip}") from exc

        if not isinstance(data, dict):
            raise EnrichError(f"ip-api 返回了非预期的响应结构：{ip}")

        # status 为 fail 时，message 通常能说明原因（如 invalid query、private range）
        if data.get("status") != "success":
            message = data.get("message")
            detail = f"：{message}" if message else ""
            raise EnrichError(f"ip-api 查询 {ip} 失败{detail}")

        return IpInfo(
            ip=data.get("query") or ip,
            country=data.get("country"),
            country_code=data.get("countryCode"),
            region=data.get("regionName"),
            region_code=data.get("region"),
            city=data.get("city"),
            zip_code=data.get("zip"),
            lat=data.get("lat"),
            lon=data.get("lon"),
            isp=data.get("isp"),
            asn=normalize_asn(data.get("as")),
        )
