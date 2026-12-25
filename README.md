# clash-play-cdn

Google Play **下载 CDN 直连**规则集（Clash / mihomo rule-provider），自动从上游规则库同步。

## 为什么需要

在国内网络下，Google Play 商店页面可以走代理正常加载，但 APK / 分包下载走的是 Play 的下载 CDN
（`*.xn--ngstr-lra8j.com`，即 ångström CDN，以及 `gvt*.com`）。把代理节点访问这些 CDN 容易超时，
而直连一般能解析到国内运营商缓存节点、速度更快。通用规则集（如 Loyalsoldier）会把这些域名归到
代理，于是出现「Play 有网但下载卡住」。

本规则集只包含上述下载 CDN 域名，不包含 `play.googleapis.com`、`play-fe.googleapis.com`、
`play-lh.googleusercontent.com` 等必须走代理的 Google Play API/图片域名。

## 订阅地址

通过 jsDelivr（国内可直连，主地址）：

```
https://testingcf.jsdelivr.net/gh/lisyfun/clash-play-cdn@main/play-cdn.yaml
```

其他可用 jsDelivr 镜像（内容一致，个别节点缓存可能滞后）：

- `https://gcore.jsdelivr.net/gh/lisyfun/clash-play-cdn@main/play-cdn.yaml`
- `https://cdn.jsdelivr.net/gh/lisyfun/clash-play-cdn@main/play-cdn.yaml`
- `https://fastly.jsdelivr.net/gh/lisyfun/clash-play-cdn@main/play-cdn.yaml`

备用（GitHub Raw，国内通常需要代理才能拉取）：

```
https://raw.githubusercontent.com/lisyfun/clash-play-cdn/main/play-cdn.yaml
```

## 在 Clash Mi / mihomo 中使用

`rule-providers` 里添加：

```yaml
rule-providers:
  play-cdn:
    type: http
    behavior: domain
    format: yaml
    url: "https://testingcf.jsdelivr.net/gh/lisyfun/clash-play-cdn@main/play-cdn.yaml"
    path: ./ruleset/play-cdn.yaml
    interval: 86400
```

`rules` 里加一条（放在代理规则之前，最好放在前面以免被广告/拒绝规则拦截）：

```yaml
  - RULE-SET,play-cdn,DIRECT
```

## 自动更新方式

`.github/workflows/update.yml` 每天北京时间 05:17 运行一次 `scripts/update.py`（也可手动触发）：

- 拉取 `v2fly/domain-list-community` 的 `data/google-play`（GitHub Raw 失败时自动改走 jsDelivr 镜像）
- 拉取 `blackmatrix7/ios_rule_script` 的 `Google.list`（同样带 jsDelivr 回退）
- 按 Play CDN 特征（`xn--ngstr-lra8j.com`、`gvt*.com`）过滤、去重并排序
- 合并 `extra-domains.txt` 里手动补充的域名
- 有变化时重新生成 `play-cdn.yaml` 并自动提交

本地手动运行：

```bash
python3 scripts/update.py
```

需要临时补充域名时，直接编辑 `extra-domains.txt`（每行一个域名），提交后下次运行即可生效。

## 文件说明

| 文件 | 说明 |
|---|---|
| `play-cdn.yaml` | 生成的 Clash rule-provider（`behavior: domain`） |
| `sources.json` | 上游来源与输出配置 |
| `extra-domains.txt` | 手动补充域名 |
| `scripts/update.py` | 更新脚本（纯 Python 标准库） |
| `.github/workflows/update.yml` | 每日自动更新工作流 |
