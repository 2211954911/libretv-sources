# libretv-sources

把自维护的**点播源 / 直播源**清单编译成 [LibreTV](https://github.com/LibreSpark/LibreTV) 可直接订阅的 **LibreTV-SourceList JSON（version 2）**，由 GitHub Actions 每 6 小时探活并回写 `sources.json`。

```
libretv-sources/
├─ .github/workflows/update-sources.yml   # 定时探活 + 生成 + 提交
├─ build_sources.py                      # 校验、去重、探活、生成
├─ data/
│  ├─ sources.json                       # 你自己填：点播源
│  ├─ live_sources.json                  # 你自己填：直播源
│  └─ health.json                        # 探活报告（脚本生成）
└─ sources.json                          # 订阅产物（脚本生成，提交回仓库）
```

## 数据格式

`data/sources.json`（点播，苹果 CMS V10 接口）：

```json
[
  {
    "name": "我的点播源",
    "url": "https://你的接口域名/api.php/provide/vod",
    "detail": "https://你的接口域名",
    "isAdult": false
  }
]
```

`data/live_sources.json`（直播，M3U）：

```json
[
  {
    "name": "我的直播源",
    "url": "https://你的地址/list.m3u",
    "epg": "https://你的地址/epg.xml.gz"
  }
]
```

`url` 必填且限公网 http/https，内网/回环地址会被丢弃；`name` 缺省时 LibreTV 用主机名；`detail` 供列表接口取不到播放地址的源使用；`isAdult: true` 会受 LibreTV 的成人内容过滤开关约束；`epg` 只影响直播节目单。

## 本地生成

```powershell
$env:PYTHONUTF8=1
python build_sources.py            # 只校验、去重、生成
python build_sources.py --check    # 再加并发探活（8 秒超时），剔除不可达条目
```

上限与 LibreTV 端一致：点播 100 条、直播 50 条；按归一化地址（去尾部斜杠与空的 `?` / `#`）去重；探活结果写 `data/health.json`，401/403 视为不可用（需要鉴权或防盗链）。

## 订阅地址

仓库需为 **Public**（LibreTV 是服务端匿名拉取，私有仓库的 raw 一律 404）。

```
https://raw.githubusercontent.com/<用户名>/libretv-sources/main/sources.json
```

国内 raw 打不开时用 jsDelivr 镜像（约 12 小时缓存）：

```
https://cdn.jsdelivr.net/gh/<用户名>/libretv-sources@main/sources.json
```

在 LibreTV 里「设置 → 源管理 → 数据源订阅」粘贴地址订阅；也可以写进部署配置：

```
DEFAULT_SUBSCRIPTIONS=["https://cdn.jsdelivr.net/gh/<用户名>/libretv-sources@main/sources.json"]
```

## Actions 权限（跑一次必看）

仓库 **Settings → Actions → General → Workflow permissions** 选 **Read and write permissions** 并保存，否则 workflow 生成后无法把 `sources.json` 提交回来，会报 403。

工作流每 6 小时跑一次，也可以在 Actions → `update-sources` → **Run workflow** 手动触发；`push` 到 `main` 且改动 `data/`、脚本或 workflow 时也会自动跑一次。

## 说明

- 仓库只做格式编译与可用性检查，**不内置任何采集站**；`data/sources.json` 默认空数组，请填你自建或已获授权的接口。
- 收录他人未授权影视接口/直播流并公开分发可能涉及侵权，请自行确认使用范围，且不要用于商业用途。
- 探活跑在 GitHub 的境外机器上，测的是境外连通性；本机能不能播，以 LibreTV 里「批量探活」的结果为准。
