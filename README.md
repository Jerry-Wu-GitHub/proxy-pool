# proxy-pool

异步代理池：并发 **采集** 公开代理、**检测** 可用性与匿名级别、**补全** IP 情报，并对外提供带排序与筛选的查询接口。

- 全异步（`asyncio` + `httpx`），采集、检测、补全三阶段流水线化运行
- 每个阶段内部有多个数据源，失败自动切换到下一个
- 检测状态与 IP 情报持久化到 SQLite（`aiosqlite`），过期自动重新检测 / 清理
- 代理情报优先读缓存，未命中或过期才请求服务商，并对同一 IP 的并发查询去重
- 一条 `get_proxies()` 即可按响应时间、存活时长、匿名等级等维度查询

## 工作流程

```
           ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
 数据源 ──▶│  Collectors  │──▶│   Checkers   │──▶│  Enrichers   │
           │  并发采集     │   │  并发检测     │   │  情报补全     │
           └──────────────┘   └──────┬───────┘   └──────┬───────┘
                                    │ 可用代理           │ IpInfo
                                    ▼                   ▼
                              ┌────────────────────────────┐
                              │      SQLite (aiosqlite)     │
                              │  proxies / ip_info 两张表   │
                              └──────────────┬─────────────┘
                                             │ 过期代理送回检测
                                             ▼
                                    ┌─────────────────┐
                                    │  get_proxies()  │
                                    └─────────────────┘
```

1. **采集**：各采集器由独立任务驱动，持续产出代理；单个采集器异常会退避重启，不影响其他采集器。
2. **检测**：检测器池按轮询顺序选择检测器，单个检测器抛错时切换下一个；结果写入数据库，可用代理进入补全队列。
3. **补全**：先查数据库缓存，未命中或过期时轮询各补全器；同一 IP 的并发查询会合并。
4. **维护**：定期把超过 `PROXY_TTL` 的代理重新送入检测，并清理超过 `IP_CACHE_TTL` 的 IP 情报。

## 环境要求

- Python **3.12+**（使用了 `typing.override`）
- 依赖见 [`requirements.txt`](requirements.txt)

## 安装

```bash
cd /path/to/your/project
git submodule add https://github.com/Jerry-Wu-GitHub/proxy-pool.git proxy_pool
pip install -r proxy_pool/requirements.txt
```

> 这里将仓库检出到 `proxy_pool/`，以便作为 Python 包导入。下文示例统一以 `proxy_pool` 作为导入名。

## 快速开始

```python
import asyncio

from proxy_pool import get_proxies, shutdown


async def main() -> None:
    # 首次调用会自动启动全局管道，并在后台持续采集 / 检测 / 补全
    proxies = await get_proxies(limit=10)

    for proxy in proxies:
        info = proxy.metadata
        print(
            proxy,                       # http://1.2.3.4:8080
            proxy.status.response_time_ms,
            proxy.status.anonymity_level,
            info.country if info else None,
        )

    await shutdown()                     # 停止管道并释放连接


asyncio.run(main())
```

### 排序

```python
# 按响应时间从快到慢
proxies = await get_proxies(limit=20, sort_by="response_time")

# 按存活时长从长到短（first_seen_at 至今天数）
proxies = await get_proxies(limit=20, sort_by="alive_time", descending=True)

# 按匿名等级从高到低：elite > anonymous > transparent
proxies = await get_proxies(limit=20, sort_by="anonymity", descending=True)
```

支持的排序字段：

| `sort_by` | 含义 |
| --- | --- |
| `response_time` / `response_time_ms` / `latency` | 响应时间 |
| `alive_time` / `alive_duration` / `survival_time` / `lifetime` | 存活时长 |
| `anonymity` / `anonymity_level` | 匿名等级 |
| `checked_at` | 最近检测时间 |
| `first_seen_at` / `last_seen_at` | 首次 / 最近可用时间 |
| `host` / `port` | 主机 / 端口 |

### 筛选

```python
# 只要 http 或 https 代理
proxies = await get_proxies(schemes=["http", "https"])

# 高匿、位于美国或日本、且响应时间可排序的组合筛选
proxies = await get_proxies(
    anonymity="elite",
    country_codes=["US", "JP"],
    sort_by="response_time",
)
```

筛选字段（均支持传入单个值或列表，常用字段还支持复数别名）：

`scheme`、`host`、`ip`、`port`、`anonymity`、`reachable`、`usable`、
`country`、`country_code`、`region`、`region_code`、`city`、`zip_code`、
`isp`、`carrier`、`asn`。

> `usable` 默认即为 `True`，查询只会返回可用代理；如需包含不可用代理，显式传 `usable=False`（或列表）。

## API

从包根导出：

```python
from proxy_pool import (
    ProxyPipeline,
    get_pipeline,
    get_proxies,
    start,
    stop,
    shutdown,
)
```

### `get_proxies(...)`

```python
async def get_proxies(
    limit: int | None = None,
    *,
    sort_by: str | None = None,
    descending: bool = False,
    auto_start: bool = True,
    **filters,
) -> list[Proxy]:
    ...
```

- `limit`：最多返回数量，`None` 表示不限制。
- `sort_by`：排序字段，见上表。
- `descending`：是否逆序。
- `auto_start`：是否自动启动全局管道，默认 `True`。
- `filters`：筛选字段，见上表。

### 生命周期

| 函数 | 作用 |
| --- | --- |
| `start()` | 启动全局管道并返回它 |
| `stop()` | 停止后台任务 |
| `shutdown()` | 停止管道并关闭所有连接与数据库 |
| `get_pipeline()` | 获取全局唯一 `ProxyPipeline` 实例 |

也可以不使用全局单例，自行构造并控制：

```python
from proxy_pool import ProxyPipeline
from proxy_pool.collectors import Monosans, Proxifly
from proxy_pool.checkers import HttpBin
from proxy_pool.enrichers import IpApi

pipeline = ProxyPipeline(
    collectors=[Monosans(), Proxifly()],
    checkers=[HttpBin()],
    enrichers=[IpApi()],
    check_concurrency=100,
    enrich_concurrency=20,
)
await pipeline.start()
proxies = await pipeline.get_proxies(limit=50)
await pipeline.aclose()
```

`ProxyPipeline` 的常用参数：`check_concurrency`（默认 200，可由 `CHECK_CONCURRENCY` 配置）、`enrich_concurrency`（默认 10）、`queue_size`（默认 10000）、`recheck_batch`（默认 200）、`cleanup_interval`（默认 300 秒）。

## 配置

配置来自环境变量（启动时读取 `.env`，且 `override=True`），未设置时回退到 `constants.py` 中的默认值。

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DATA_DIR` | `./data` | 持久化数据目录（SQLite 文件位于 `<DATA_DIR>/proxy-pool.db`） |
| `IP_CACHE_TTL` | `86400` | IP 情报缓存时长（秒） |
| `PROXY_TTL` | `600` | 代理状态有效期（秒），过期后重新检测 |
| `CHECK_CONCURRENCY` | `200` | 检测并发数 |
| `CHECK_TIMEOUT` | `8` | 单次检测请求的超时时间（秒） |

各 Provider 的 `base_url` 可用 `{ID}_BASE_URL` 形式覆盖：

| Provider | 环境变量 | 默认地址 |
| --- | --- | --- |
| 89IP | `EIGHT_NINE_IP_BASE_URL` | `https://www.89ip.cn/` |
| GeoNode | `GEO_NODE_BASE_URL` | `https://proxylist.geonode.com/` |
| TheSpeedX | `THE_SPEED_X_BASE_URL` | `https://raw.githubusercontent.com/` |
| monosans | `MONOSANS_BASE_URL` | `https://raw.githubusercontent.com/` |
| ShiftyTR | `SHIFTY_TR_BASE_URL` | `https://raw.githubusercontent.com/` |
| Proxifly | `PROXIFLY_BASE_URL` | `https://raw.githubusercontent.com/` |
| vakhov | `VAKHOV_BASE_URL` | `https://raw.githubusercontent.com/` |
| ALIILAPRO | `ALIILAPRO_BASE_URL` | `https://raw.githubusercontent.com/` |
| iplocate | `IP_LOCATE_BASE_URL` | `https://raw.githubusercontent.com/` |
| mmpx12 | `MMPX12_BASE_URL` | `https://raw.githubusercontent.com/` |
| RoosterKid | `ROOSTER_KID_BASE_URL` | `https://raw.githubusercontent.com/` |
| ZloiUser | `ZLOI_USER_BASE_URL` | `https://raw.githubusercontent.com/` |
| DatabayLabs | `DATABAY_LABS_BASE_URL` | `https://raw.githubusercontent.com/` |
| Hookzof | `HOOKZOF_BASE_URL` | `https://raw.githubusercontent.com/` |
| Sunny9577 | `SUNNY_9577_BASE_URL` | `https://raw.githubusercontent.com/` |
| Zaeem20 | `ZAEEM20_BASE_URL` | `https://raw.githubusercontent.com/` |
| Jetkai | `JETKAI_BASE_URL` | `https://raw.githubusercontent.com/` |
| Proxy4Parsing | `PROXY4PARSING_BASE_URL` | `https://raw.githubusercontent.com/` |
| Prxchk | `PRXCHK_BASE_URL` | `https://raw.githubusercontent.com/` |
| B4rc0deTm | `B4RC0DE_TM_BASE_URL` | `https://raw.githubusercontent.com/` |
| SpysMe | `SPYS_ME_BASE_URL` | `https://spys.me/` |
| ProxySpace | `PROXY_SPACE_BASE_URL` | `https://proxyspace.pro/` |
| OfficialPutuid | `OFFICIAL_PUTUID_BASE_URL` | `https://raw.githubusercontent.com/` |
| Anonym0usWork1221 | `ANONYM0US_WORK_1221_BASE_URL` | `https://raw.githubusercontent.com/` |
| ProxyListDownload | `PROXY_LIST_DOWNLOAD_BASE_URL` | `https://www.proxy-list.download/` |
| Rdavydov | `RDAVYDOV_BASE_URL` | `https://raw.githubusercontent.com/` |
| ProxyScrape | `PROXY_SCRAPE_BASE_URL` | `https://raw.githubusercontent.com/` |
| Elliottophellia | `ELLIOTTOPHELLIA_BASE_URL` | `https://raw.githubusercontent.com/` |
| VannDev | `VANN_DEV_BASE_URL` | `https://raw.githubusercontent.com/` |
| Argh94 | `ARGH94_BASE_URL` | `https://raw.githubusercontent.com/` |
| Dpangestuw | `DPANGESTUW_BASE_URL` | `https://raw.githubusercontent.com/` |
| Themiralay | `THEMIRALAY_BASE_URL` | `https://raw.githubusercontent.com/` |
| SocketFetcher | `SOCKET_FETCHER_BASE_URL` | —（未启用） |
| HttpBin | `HTTP_BIN_BASE_URL` | `https://httpbin.org/` |
| ip-api | `IP_API_BASE_URL` | `http://ip-api.com/` |
| ip2location | `IP2_LOCATION_BASE_URL` | `https://api.ip2location.io/` |
| ipdata | `IP_DATA_BASE_URL` | `https://ipdata.info/` |

> 内置检测器依赖 httpbin 风格接口；若默认站点不可达，可自建 httpbin 并通过 `HTTP_BIN_BASE_URL` 指向它。

## 内置 Provider

- **采集器**：`EightNineIp`、`GeoNode`、`TheSpeedX`、`Monosans`、`ShiftyTR`、`Proxifly`、`Vakhov`、`Aliilapro`、`IpLocate`、`Mmpx12`、`RoosterKid`、`ZloiUser`、`DatabayLabs`、`Hookzof`、`Sunny9577`、`Zaeem20`、`Jetkai`、`Proxy4Parsing`、`Prxchk`、`B4rc0deTm`、`SpysMe`、`ProxySpace`、`OfficialPutuid`、`Anonym0usWork1221`、`ProxyListDownload`、`Rdavydov`、`ProxyScrape`、`Elliottophellia`、`VannDev`、`Argh94`、`Dpangestuw`、`Themiralay`（`SocketFetcher` 需显式配置使用）
- **检测器**：`HttpBin`（根据 `origin`、请求头与直连出口 IP 判定匿名级别）
- **补全器**：`IpApi`、`Ip2Location`、`IpData`

## 项目结构

```
proxy-pool/
├── config.py            # 环境变量与全局配置
├── constants.py         # 默认常量
├── common.py            # 全局单例（Config、AsyncClient）
├── data_models/         # Proxy / ProxyStatus / IpInfo / Scheme / Anonymity
├── providers/           # Provider 基类：base_url、HTTP 请求封装
├── collectors/          # 采集器：各公开代理数据源
├── checkers/            # 检测器：连通性、可用性、匿名级别
├── enrichers/           # 补全器：IP 地理位置、ISP、ASN
├── pipeline/            # 采集 → 检测 → 补全 流水线与查询入口
│   ├── collector.py     # 并发驱动多个采集器
│   ├── checker.py       # 检测器池（失败切换）
│   ├── enricher.py      # 补全器池（缓存 + 失败切换）
│   └── pipeline.py      # ProxyPipeline 与模块级 API
├── db/                  # SQLite 持久化（proxies、ip_info）
├── utils/               # 工具函数
└── docs/prompt.md       # 设计任务书
```

## 数据模型

- `Proxy(host, port, scheme, status, metadata)`：以 `host + port + scheme` 唯一标识；`status` 为检测状态，`metadata` 为 IP 情报。相等性比较只看身份字段。
- `ProxyStatus(reachable, usable, response_time_ms, anonymity_level, checked_at)`：连通性、可用性、响应时间、匿名级别。
- `IpInfo(ip, country, country_code, region, region_code, city, zip_code, lat, lon, carrier, isp, asn, updated_at)`：IP 情报。
- `Scheme`：`http` / `https` / `socks4` / `socks5`。
- `Anonymity`：`elite` > `anonymous` > `transparent`。

## 扩展

新增数据源只需继承对应基类并实现方法，然后加入管道：

- 采集器：继承 `BaseCollector`，实现 `async def refresh(self)`，向 `self._cache` 写入 `Proxy`，并在末尾 `await super().refresh()`。
- 检测器：继承 `BaseChecker`，实现 `async def check(self, proxy) -> ProxyStatus`。
- 补全器：继承 `BaseEnricher`，实现 `async def enrich(self, ip) -> IpInfo`。

```python
class MyCollector(BaseCollector):
    id = "MY_COLLECTOR"
    DEFAULT_BASE_URL = URL("https://example.com/")

    async def refresh(self, **kwargs) -> None:
        response = await self.request()
        for line in response.text.splitlines():
            self._cache.append(Proxy.from_socket(line))
        await super().refresh()
```

## 说明与限制

- 采集的是公开代理，稳定性与可用率取决于数据源，请自行评估合规与风险。
- `IpApi` 免费接口仅支持 HTTP 且约 45 次/分钟；`Ip2Location` 免费额度约 1000 次/天，可传 `api_key` 提升额度。
- SOCKS4 依赖底层 httpcore 支持；缺失 SOCKS 依赖时对应代理会被判为不可用而非中断流程。

## 许可

[MIT](LICENSE) © 2026 Jerry
