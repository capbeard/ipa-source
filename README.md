# capbeard IPA Source

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/capbeard/ipa-source?style=flat)](https://github.com/capbeard/ipa-source/stargazers)

[English](#english) · [中文](#中文)

<a id="english"></a>

## English

A self-maintained IPA source indexing official GitHub Release unsigned IPAs from starred open-source projects (currently 35 apps), auto-refreshed for LCSign / AltStore / SideStore subscription, update tracking, and sign-and-install.

### Subscribe

LCSign format (recommended):

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/lcsign.json
```

AltSource format (AltStore / SideStore):

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/apps.json
```

Add either URL under Sources in your signing tool.

### GitHub 100

A separate source: the top 100 most-starred GitHub projects whose releases carry an IPA, refreshed daily, with real bundle IDs.

LCSign format:

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100-lcsign.json
```

AltSource format:

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100.json
```

### Notes

- This source only indexes public open-source projects' official Release unsigned IPAs; it does not host any binaries. Sign with your own certificate before installing.
- Some main-source entries use a stable monitoring key (`com.capbeard.ipasource.*`) instead of the app's real bundle ID; that suits LCSign download/sign/update tracking. For AltStore direct-install matching, prefer the GitHub 100 source.
- Versions auto-refresh from upstream releases: newly starred IPA projects are added automatically, unstarred ones removed.
- Looking for more open-source apps and sideload packages? Try [Polaris](https://github.com/capbeard/polaris).

<a id="中文"></a>

## 中文

自维护的 IPA 软件源：汇集 GitHub 星标项目中带 IPA 的官方 Release（当前 35 个），自动刷新版本，供 LCSign / AltStore / SideStore 等工具订阅、监控更新与下载签名。

### 订阅地址

LCSign 格式（推荐）：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/lcsign.json
```

AltSource 格式（AltStore / SideStore 等通用）：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/apps.json
```

在签名工具的「软件源」里添加上面的地址即可。

### GitHub 100

单独一条源：GitHub 星标最高、Release 带 IPA 的前 100 个项目，每日自动刷新，条目为真实 Bundle ID。

LCSign 格式：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100-lcsign.json
```

AltSource 格式：

```text
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100.json
```

### 说明

- 本源仅索引公开开源项目官方 Release 未签名包，不托管安装包本体；需用自己的证书签名后安装。
- 主源部分条目的 `bundleIdentifier` 为稳定监控键（`com.capbeard.ipasource.*`），非 App 真实 Bundle ID；适合 LCSign 下载签名与更新监控，AltStore 直接安装匹配请优先用 GitHub 100 源。
- 版本信息随上游 Release 自动更新：新星标带 IPA 的项目自动加入，取消星标自动移除。
- 找更多开源应用与侧载包，可以用 [Polaris](https://github.com/capbeard/polaris)。
