#!/usr/bin/env python3
"""生成 Google Play 下载 CDN 直连规则集（Clash rule-provider）。

从上游规则库拉取域名，按 Play CDN 域名特征过滤后，输出 play-cdn.yaml。
只使用 Python 标准库，可本地运行，也可在 GitHub Actions 中定时运行。
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; clash-play-cdn/1.0)"

# Play 下载 CDN：xn--ngstr-lra8j.com（ångströ.com，Play APK CDN）及 gvt*.com（Google CDN / redirector）
CDN_RE = re.compile(r"(?:^|\.)(?:xn--ngstr-lra8j\.com|gvt[0-9]+(?:-cn)?\.com)$", re.I)
DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$")


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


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
    errors = []

    for src in cfg["sources"]:
        try:
            text = fetch(src["url"])
            found = [d for d in PARSERS[src["format"]](text) if CDN_RE.search(d)]
            print(f"[ok] {src['name']}: {len(found)} 个域名")
            domains.update(found)
        except Exception as e:  # 单个来源失败不阻塞其他来源
            errors.append(src["name"])
            print(f"[warn] {src['name']}: 拉取失败 {e}", file=sys.stderr)

    extra = ROOT / cfg["extra_domains"]
    if extra.exists():
        for raw in extra.read_text(encoding="utf-8").splitlines():
            d = raw.split("#", 1)[0].strip().lower().lstrip("*.").strip(".")
            if d:
                domains.add(d)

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

    out = ROOT / cfg["output"]
    new = "\n".join(lines) + "\n"
    old = out.read_text(encoding="utf-8") if out.exists() else None
    if old == new:
        print("规则无变化")
        return 0
    out.write_text(new, encoding="utf-8")
    print(f"已更新 {out.name}：{len(valid)} 个域名")
    if old is not None:
        old_set = set(re.findall(r"'\+\.([^']+)'", old))
        new_set = set(valid)
        for d in sorted(new_set - old_set):
            print(f"  + {d}")
        for d in sorted(old_set - new_set):
            print(f"  - {d}")
    if errors:
        print(f"注意：{len(errors)} 个来源失败，已用其余来源生成", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
