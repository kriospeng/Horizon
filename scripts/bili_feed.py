#!/usr/bin/env python3
"""Fetch Bilibili rankings and emit an RSS 2.0 feed for Horizon.

No login or Cookie required: uses the public ranking endpoint.
Output: feeds/bilibili.xml
"""

import json
import sys
import urllib.request
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

API = "https://api.bilibili.com/x/web-interface/ranking/v2?rid={rid}&type=all"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
# (标签, 分区 rid, 取前 N 条)
FEEDS = [("全站", 0, 30), ("科技", 188, 20)]
OUT = Path("feeds/bilibili.xml")


def fetch(rid: int) -> list[dict]:
    req = urllib.request.Request(
        API.format(rid=rid),
        headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("code") != 0:
        raise RuntimeError(f"bilibili api code={payload.get('code')} msg={payload.get('message')}")
    return payload.get("data", {}).get("list") or []


def main() -> int:
    now = format_datetime(datetime.now(timezone.utc))
    items: list[str] = []
    seen: set[str] = set()

    for label, rid, limit in FEEDS:
        try:
            videos = fetch(rid)
        except Exception as exc:  # keep the feed alive if one section fails
            print(f"[warn] rid={rid} failed: {exc}", file=sys.stderr)
            continue
        print(f"[info] rid={rid} returned {len(videos)} videos")
        for video in videos[:limit]:
            bvid = video.get("bvid")
            if not bvid or bvid in seen:
                continue
            seen.add(bvid)
            stat = video.get("stat") or {}
            owner = (video.get("owner") or {}).get("name") or ""
            tname = video.get("tname") or ""
            title = video.get("title") or bvid
            url = f"https://www.bilibili.com/video/{bvid}"
            desc = " · ".join(
                part
                for part in (
                    f"B站{label}排行",
                    f"UP主 {owner}" if owner else "",
                    f"分区 {tname}" if tname else "",
                    f"播放 {stat.get('view')}" if stat.get("view") else "",
                    f"弹幕 {stat.get('danmaku')}" if stat.get("danmaku") else "",
                )
                if part
            )
            items.append(
                "<item>"
                f"<title>{escape(f'B站{label}：{title}')}</title>"
                f"<link>{escape(url)}</link>"
                f'<guid isPermaLink="false">{escape(bvid)}</guid>'
                f"<description>{escape(desc)}</description>"
                f"<pubDate>{now}</pubDate>"
                "</item>"
            )

    if not items:
        print("[error] no items collected", file=sys.stderr)
        return 1

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n<channel>\n'
        "<title>B站热门</title>\n"
        "<link>https://www.bilibili.com/ranking</link>\n"
        "<description>Bilibili 全站与科技分区排行，供 Horizon 日报使用</description>\n"
        "<language>zh-cn</language>\n"
        f"<lastBuildDate>{now}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n</channel>\n</rss>\n"
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(xml, encoding="utf-8")
    print(f"[info] wrote {OUT} with {len(items)} items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
