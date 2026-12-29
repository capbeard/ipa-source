# capbeard IPA 源

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/capbeard/ipa-source?style=flat)](https://github.com/capbeard/ipa-source/stargazers)

自维护的 IPA 软件源：汇集 GitHub 星标项目中带 IPA 的官方 Release（当前 35 个），自动刷新版本，供 LCSign / AltStore / SideStore 等工具订阅、监控更新与下载签名。

## 订阅地址

LCSign 格式（推荐）：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/lcsign.json
```

AltSource 格式（AltStore / SideStore 等通用）：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/apps.json
```

在签名工具的「软件源」里添加上面的地址即可。

## GitHub 100

单独一条源：GitHub 星标最高、Release 带 IPA 的前 100 个项目，每日自动刷新，条目为真实 Bundle ID。

LCSign 格式：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100-lcsign.json
```

AltSource 格式：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100.json
```

## 说明

- IPA 均来自各项目官方 GitHub Release，为未签名包，需用自己的证书签名后安装。
- 主源部分条目的 `bundleIdentifier` 为稳定监控键（`com.capbeard.ipasource.*`），非 App 真实 Bundle ID；适合 LCSign 下载签名与更新监控，AltStore 直接安装匹配请优先用 GitHub 100 源。
- 版本信息随上游 Release 自动更新：新星标带 IPA 的项目自动加入，取消星标自动移除。
- 找更多开源应用与侧载包，可以用 [Polaris](https://github.com/capbeard/polaris)。
