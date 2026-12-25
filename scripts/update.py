#!/usr/bin/env python3
"""生成 Google Play 下载 CDN 直连规则集（Clash rule-provider）。

从上游规则库拉取域名（Raw 失败时自动切 jsDelivr 镜像），按 Play CDN 域名特征过滤，
合并 extra-domains.txt 后输出 play-cdn.yaml。仅使用 Python 标准库。
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; clash-play-cdn/1.0)"

# Play 下载 CDN：xn--ngstr-lra8j.com（ångströ.com，Play APK CDN）及 gvt*.com（Google CDN / redirector）
CDN_RE = re.compile(r"(?:^|\.)(?:xn--ngstr-lra8j\.com|gvt[0-9]+(?:-cn)?\.com)$", re.I)
DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$")


def fetch(url: str, attempts: int = 2) -> str:
    last_err = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last_err = e
            if i + 1 < attempts:
                time.sleep(2)
    raise last_err


def fetch_source(src: dict) -> str:
    urls = src.get("urls") or [src["url"]]
    last_err = None
    for url in urls:
        try:
            return fetch(url)
        except Exception as e:
            last_err = e
            print(f"  [warn] {url}: {e}", file=sys.stderr)
    raise last_err


def parse_v2fly(text: str) -> list[str]:
    """v2fly/domain-list-community 格式：每行一个域名，可带 full:/domain: 前缀与 @attr 后缀。"""
    out = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith(("regexp:", "keyword:")):
            continue
        line = re.split(r"\s+", line, maxsplit=1)[0]
        for prefix in ("full:", "domain:", "include:"):
            if line.startswith(prefix):
                line = line[len(prefix):]
        out.append(line.lower().strip("."))
    return out


def parse_clash_list(text: str) -> list[str]:
    """Clash 规则列表格式：DOMAIN-SUFFIX,example.com / DOMAIN,example.com。"""
    out = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2 and parts[0].upper() in ("DOMAIN", "DOMAIN-SUFFIX"):
            out.append(parts[1].lower().strip("."))
    return out


PARSERS = {"v2fly": parse_v2fly, "clash-list": parse_clash_list}


def main() -> int:
    cfg = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    domains: set[str] = set()
    failed = []

    for src in cfg["sources"]:
        try:
            found = [d for d in PARSERS[src["format"]](fetch_source(src)) if CDN_RE.search(d)]
            print(f"[ok] {src['name']}: {len(found)} 个域名")
            domains.update(found)
        except Exception as e:  # 单个来源失败时保留旧域名，不丢规则
            failed.append(src["name"])
            print(f"[warn] {src['name']}: 全部地址拉取失败 {e}", file=sys.stderr)

    extra = ROOT / cfg["extra_domains"]
    if extra.exists():
        for raw in extra.read_text(encoding="utf-8").splitlines():
            d = raw.split("#", 1)[0].strip().lower().lstrip("*.").strip(".")
            if d:
                domains.add(d)

    out = ROOT / cfg["output"]
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    old_set = set(re.findall(r"'\+\.([^']+)'", old))
    if failed:
        if not domains - old_set:
            print("所有上游都失败且没有新来源，放弃更新", file=sys.stderr)
            return 1
        domains.update(old_set)
        print(f"[warn] {len(failed)} 个来源失败，已保留旧规则集里的 {len(old_set)} 个域名", file=sys.stderr)

    valid = sorted(d for d in domains if DOMAIN_RE.match(d) and CDN_RE.search(d))
    if not valid:
        print("没有解析到任何有效域名，放弃更新", file=sys.stderr)
        return 1

    lines = [
        "# 由 scripts/update.py 自动生成，请勿手工编辑。",
        "# 用途：Google Play 下载 CDN 直连（Clash rule-provider，behavior: domain）",
        "# 来源：" + "、".join(s["name"] for s in cfg["sources"]) + "、extra-domains.txt",
        f"# 域名数量：{len(valid)}",
        "payload:",
    ] + [f"  - '+.{d}'" for d in valid]

    new = "\n".join(lines) + "\n"
    if old == new:
        print("规则无变化")
        return 0
    out.write_text(new, encoding="utf-8")
    print(f"已更新 {out.name}：{len(valid)} 个域名")
    for d in sorted(set(valid) - old_set):
        print(f"  + {d}")
    for d in sorted(old_set - set(valid)):
        print(f"  - {d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
