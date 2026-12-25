#!/usr/bin/env python3
"""Build GitHub 100: top 100 starred GitHub repos whose releases carry an IPA.

Candidate pool comes from GitHub Search (iOS topics / Swift, sorted by
stars); each candidate's recent releases are checked for .ipa/.tipa assets
until 100 qualify. Publishes github-100.json (AltSource, for Getipa) and
github-100-lcsign.json (LCSign flat format). Runs in GitHub Actions with
GITHUB_TOKEN; no external dependencies.
"""
import datetime
import json
import plistlib
import struct
import zlib
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TARGET = 100
QUERIES = [
    "topic:ios stars:>300 fork:false archived:false",
    "topic:ios-app stars:>100 fork:false archived:false",
    "topic:iphone stars:>100 fork:false archived:false",
    "topic:ipad stars:>100 fork:false archived:false",
    "topic:swiftui stars:>300 fork:false archived:false",
    "language:Swift stars:>1000 fork:false archived:false",
    "language:Objective-C stars:>500 fork:false archived:false",
]


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "capbeard-github100-updater",
            **({"Authorization": "Bearer " + TOKEN} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def candidates():
    pool = {}
    for q in QUERIES:
        for page in (1, 2, 3):
            path = (
                "/search/repositories?q="
                + urllib.parse.quote(q)
                + f"&sort=stars&order=desc&per_page=100&page={page}"
            )
            try:
                items = api(path).get("items", [])
            except Exception as e:
                print(f"WARN search {q} p{page}: {e}", file=sys.stderr)
                break
            for repo in items:
                pool[repo["full_name"]] = repo
            if len(items) < 100:
                break
    return sorted(pool.values(), key=lambda r: -r["stargazers_count"])


def pick_asset(assets):
    ipas = [a for a in assets if a["name"].lower().endswith((".ipa", ".tipa"))]
    if not ipas:
        return None
    for a in ipas:
        if "tvos" not in a["name"].lower():
            return a
    return ipas[0]


def latest_ipa_release(full):
    for rel in api(f"/repos/{full}/releases?per_page=10"):
        if rel.get("draft"):
            continue
        asset = pick_asset(rel.get("assets", []))
        if asset:
            return rel, asset
    return None


def clean_version(tag):
    v = tag.lstrip("vV")
    return re.sub(r"-release$", "", v)


def fmt_stars(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


FAKE_PREFIX = "com.capbeard.github100."


def _range(url, start, end):
    req = urllib.request.Request(
        url,
        headers={"Range": f"bytes={start}-{end}", "User-Agent": "capbeard-github100-updater"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def real_bundle_id(url, size):
    """Read CFBundleIdentifier from the IPA's Info.plist via HTTP Range.

    An IPA is a zip: fetch the end-of-central-directory and central
    directory from the tail, then only the Info.plist entry itself
    (~70-160 KB per app instead of the whole IPA). Returns None on
    any failure so the caller can fall back.
    """
    if not size:
        return None
    tail_start = max(0, size - 65557)
    tail = _range(url, tail_start, size - 1)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        return None
    cd_size, cd_off = struct.unpack_from("<II", tail, i + 12)
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        return None  # zip64: not handled, fall back
    cd = _range(url, cd_off, cd_off + cd_size - 1)
    pos, target = 0, None
    while pos < len(cd) - 46 and cd[pos : pos + 4] == b"PK\x01\x02":
        method, = struct.unpack_from("<H", cd, pos + 10)
        csize, = struct.unpack_from("<I", cd, pos + 20)
        nlen, elen, clen = struct.unpack_from("<HHH", cd, pos + 28)
        lho, = struct.unpack_from("<I", cd, pos + 42)
        name = cd[pos + 46 : pos + 46 + nlen].decode("utf-8", "replace")
        if name.startswith("Payload/") and name.count("/") == 2 and name.endswith(".app/Info.plist"):
            target = (method, csize, lho)
            break
        pos += 46 + nlen + elen + clen
    if not target:
        return None
    method, csize, lho = target
    hdr = _range(url, lho, lho + 29)
    nlen, elen = struct.unpack_from("<HH", hdr, 26)
    start = lho + 30 + nlen + elen
    raw = _range(url, start, start + csize - 1)
    data = zlib.decompress(raw, -15) if method == 8 else raw
    return plistlib.loads(data).get("CFBundleIdentifier")


def previous_bundle_ids():
    """Reuse real bundle IDs from the last run for unchanged download URLs."""
    cache = {}
    try:
        with open(os.path.join(ROOT, "github-100.json"), encoding="utf-8") as f:
            for app in json.load(f).get("apps", []):
                bid = app.get("bundleIdentifier", "")
                versions = app.get("versions") or [{}]
                url = versions[0].get("downloadURL", "")
                if url and bid and not bid.startswith(FAKE_PREFIX):
                    cache[url] = bid
    except Exception:
        pass
    return cache


BUNDLE_CACHE = previous_bundle_ids()


def build_app(rank, repo, rel, asset):
    full = repo["full_name"]
    owner, name = full.split("/", 1)
    desc = (repo.get("description") or "").strip()
    slug = re.sub(r"[^a-z0-9]+", "-", full.lower()).strip("-")
    notes = (rel.get("body") or "").strip()
    if len(notes) > 1500:
        notes = notes[:1500] + "\n…"
    subtitle = f"#{rank} · ★{fmt_stars(repo['stargazers_count'])}"
    if desc:
        subtitle += " · " + desc[:50]
    localized = (
        (desc or "一个开源项目，具体功能请点下面链接到项目主页查看。")
        + f"\n\nGitHub 星标：{repo['stargazers_count']}"
        + f"\n项目主页：https://github.com/{full}"
        + f"\n当前 Release：{rel['html_url']}"
    )
    if notes:
        localized += f"\n\n【最新版更新内容】\n{notes}"
    url = asset["browser_download_url"]
    bundle_id = BUNDLE_CACHE.get(url)
    if not bundle_id:
        try:
            bundle_id = real_bundle_id(url, asset.get("size") or 0)
        except Exception as e:
            print(f"WARN bundle id {full}: {e}", file=sys.stderr)
    if not bundle_id:
        # Last resort only: a placeholder ID breaks installed-app
        # matching in Getipa, so log it loudly instead of hiding it.
        print(f"WARN placeholder bundle id for {full}", file=sys.stderr)
        bundle_id = f"{FAKE_PREFIX}{slug}"
    return {
        "name": name,
        "bundleIdentifier": bundle_id,
        "developerName": owner,
        "subtitle": subtitle,
        "localizedDescription": localized,
        "versions": [
            {
                "version": clean_version(rel["tag_name"]),
                "date": rel.get("published_at") or "",
                "downloadURL": asset["browser_download_url"],
                "size": asset.get("size") or 0,
                "localizedDescription": notes or f"项目主页：https://github.com/{full}",
            }
        ],
        "iconURL": (repo.get("owner") or {}).get("avatar_url", ""),
        "category": "utilities",
        "tintColor": "#24292F",
        "screenshots": ["https://opengraph.githubassets.com/1/" + full],
    }


def main():
    apps = []
    checked = 0
    for repo in candidates():
        if len(apps) >= TARGET:
            break
        checked += 1
        try:
            found = latest_ipa_release(repo["full_name"])
        except Exception as e:
            print(f"WARN {repo['full_name']}: {e}", file=sys.stderr)
            continue
        if found:
            apps.append(build_app(len(apps) + 1, repo, *found))
            print(f"#{len(apps)} {repo['full_name']} stars={repo['stargazers_count']}")
    print(f"checked {checked} candidates, collected {len(apps)}")
    if len(apps) < 50:
        print("ERROR too few apps, keeping previous files", file=sys.stderr)
        sys.exit(1)
    src = {
        "name": "GitHub 100",
        "subtitle": f"GitHub 星标最高、带 IPA 的前 {len(apps)} 个项目",
        "description": (
            "由 capbeard 维护：按 GitHub 星标排序，汇集 Release 带 IPA 的前 100 个项目，"
            "供 Getipa / LCSign 等工具订阅监控与下载签名。IPA 均来自各项目官方 Release，"
            "未签名，需自行签名安装。每日自动刷新。"
        ),
        "tintColor": "#24292F",
        "apps": apps,
    }
    with open(os.path.join(ROOT, "github-100.json"), "w", encoding="utf-8") as f:
        json.dump(src, f, ensure_ascii=False, indent=2)
        f.write("\n")
    today_vn = (
        datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    ).date()
    lc_apps = []
    for app in apps:
        v = app["versions"][0]
        date = v.get("date") or ""
        if len(date) == 10:
            date += "T00:00:00Z"
        updated_today = False
        try:
            dt = datetime.datetime.fromisoformat(date.replace("Z", "+00:00"))
            updated_today = (dt + datetime.timedelta(hours=7)).date() == today_vn
        except ValueError:
            pass
        prefix = "【今日更新】" if updated_today else ""
        lc_apps.append(
            {
                "name": app["name"],
                "type": "1",
                "bundleIdentifier": app["bundleIdentifier"],
                "developerName": app["developerName"],
                "version": v["version"],
                "versionDate": date,
                "versionDescription": v.get("localizedDescription", ""),
                "subtitle": prefix + app["subtitle"],
                "localizedDescription": prefix + app["localizedDescription"],
                "category": "GitHub 100",
                "lock": "0",
                "downloadURL": v["downloadURL"],
                "isLanZouCloud": "0",
                "iconURL": app["iconURL"],
                "tintColor": app["tintColor"].lstrip("#"),
                "size": str(v.get("size") or 0),
                "screenshots": app["screenshots"],
            }
        )
    lc = {
        "name": "GitHub 100",
        "identifier": "capbeard.github-100",
        "sourceURL": "https://raw.githubusercontent.com/capbeard/ipa-source/main/github-100-lcsign.json",
        "sourceicon": "https://raw.githubusercontent.com/capbeard/ipa-source/main/icons/source-icon.png",
        "iconURL": "https://raw.githubusercontent.com/capbeard/ipa-source/main/icons/source-icon.png",
        "message": src["description"],
        "apps": lc_apps,
    }
    with open(os.path.join(ROOT, "github-100-lcsign.json"), "w", encoding="utf-8") as f:
        json.dump(lc, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
