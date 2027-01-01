#!/usr/bin/env python3
"""data/*.json -> LibreTV-SourceList JSON（version 2）

data/sources.json       点播源：[{"name","url","detail","isAdult"}]
data/live_sources.json  直播源：[{"name","url","epg"}]

用法：python build_sources.py [--check]
      --check 时并发探活，剔除不可达条目，并写 data/health.json
"""

import argparse
import ipaddress
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LIST_NAME = "我的 LibreTV 源列表"
LIMITS = {"vod": 100, "live": 50}
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def norm(url: str) -> str:
    """去尾部斜杠与空的 ? / #，与 LibreTV 导入端保持一致。"""
    url = (url or "").strip()
    if not url:
        return ""
    p = urlsplit(url)
    q = p.query.rstrip("&")
    out = f"{p.scheme}://{p.netloc}{p.path}"
    if q:
        out += "?" + q
    if p.fragment:
        out += "#" + p.fragment
    return out.rstrip("/")


def public_host(host: str) -> bool:
    host = (host or "").strip("[]")
    if not host:
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        try:
            if ipaddress.ip_address(info[4][0]).is_global:
                return True
        except ValueError:
            continue
    return False


def clean(item, kind):
    url = norm(item.get("url", ""))
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not public_host(parts.hostname or ""):
        return None, f"丢弃 {url or '(空 url)'}"
    out = {"name": (item.get("name") or "").strip(), "url": url}
    if kind == "vod":
        detail = norm(item.get("detail", ""))
        if detail:
            out["detail"] = detail
        out["isAdult"] = bool(item.get("isAdult", False))
    else:
        epg = norm(item.get("epg", ""))
        if epg:
            out["epg"] = epg
    return out, ""


def load(path, kind):
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8") or "[]")
    kept, seen = [], set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        row, why = clean(item, kind)
        if row is None:
            print("  " + why)
            continue
        if row["url"] in seen:
            print(f"  去重 {row['url']}")
            continue
        seen.add(row["url"])
        kept.append(row)
    limit = LIMITS[kind]
    if len(kept) > limit:
        print(f"  截断至 {limit} 条")
        kept = kept[:limit]
    return kept


def probe(url):
    start = time.perf_counter()
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Range": "bytes=0-2047"}
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(512)
            ms = int((time.perf_counter() - start) * 1000)
            ok = 200 <= r.status < 400 and bool(body)
            return {"url": url, "ok": ok, "status": r.status, "ms": ms,
                    "error": "" if ok else "空响应"}
    except urllib.error.HTTPError as e:
        ms = int((time.perf_counter() - start) * 1000)
        return {"url": url, "ok": False, "status": e.code, "ms": ms,
                "error": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        ms = int((time.perf_counter() - start) * 1000)
        return {"url": url, "ok": False, "status": 0, "ms": ms,
                "error": type(e).__name__}


def check(items, kind):
    if not items:
        return items, []
    with ThreadPoolExecutor(max_workers=12) as pool:
        report = list(pool.map(lambda it: probe(it["url"]), items))
    alive = []
    for item, res in zip(items, report):
        if res["ok"]:
            alive.append(item)
        else:
            print(f"  探活失败 {res['error']}：{item['url']}")
    return alive, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    vod = load(DATA / "sources.json", "vod")
    live = load(DATA / "live_sources.json", "live")
    print(f"读取：点播 {len(vod)} / 直播 {len(live)}")

    if args.check:
        vod, r1 = check(vod, "vod")
        live, r2 = check(live, "live")
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "health.json").write_text(
            json.dumps(r1 + r2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"探活后：点播 {len(vod)} / 直播 {len(live)}")

    if not vod and not live:
        print("没有可用条目，先往 data/ 里填源。")
        return 1

    payload = {"name": LIST_NAME, "version": 2}
    if vod:
        payload["sources"] = vod
    if live:
        payload["liveSources"] = live

    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "sources.json").write_text(text, encoding="utf-8")
    (ROOT / "public").mkdir(exist_ok=True)
    (ROOT / "public" / "sources.json").write_text(text, encoding="utf-8")
    print(f"生成 sources.json：点播 {len(vod)} / 直播 {len(live)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
