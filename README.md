# capbeard IPA 源

汇集 GitHub 星标项目中带 IPA 的 Release（22 个），供 Getipa / LCSign 等工具订阅监控与下载签名。

## 订阅地址

```
https://raw.githubusercontent.com/capbeard/ipa-source/main/apps.json
```

在 Getipa「软件源」或 LCSign 软件源中添加上面的地址即可。

## GitHub 100

单独一条源：GitHub 星标最高、Release 带 IPA 的前 100 个项目，每日自动刷新。

```
https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100.json
```

LCSign 用 `github-100-lcsign.json`（同目录）。

## 说明

- IPA 均来自各项目官方 GitHub Release，为未签名包，需用自己的证书签名后安装。
- 源内 `bundleIdentifier` 为稳定监控键（`com.capbeard.ipasource.*`），非 App 真实 Bundle ID；适合 Getipa/LCSign 下载签名，不适合 AltStore 直接安装匹配。
- 版本信息随上游 Release 更新而维护。
