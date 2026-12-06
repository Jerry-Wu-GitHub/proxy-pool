"""
默认常量
"""

from pathlib import Path

# 持久化数据存放目录
DEFAULT_DATA_DIR: Path = Path("./data").resolve()

# IP 信息缓存时长（秒）
DEFAULT_IP_INFO_CACHE_TTL: float = 3600 * 24

# Proxy 过期时长（秒）
DEFAULT_PROXY_TTL: float = 600
