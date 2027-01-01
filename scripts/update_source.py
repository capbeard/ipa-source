#!/usr/bin/env python3
"""Refresh apps.json from each project's latest GitHub Release (incl. prereleases).

Metadata (icon, category, screenshots) is preserved from the existing
apps.json; version/date/downloadURL/size update from releases, and each
app subtitle syncs from the repo's current GitHub description.
Membership is synced with the owner's GitHub stars: newly starred repos
whose releases carry an IPA are added with placeholder metadata (avatar
icon, repo description), and repos no longer starred are removed. Set
IPA_SOURCE_SYNC=0 to keep the app list fixed.
Runs in GitHub Actions with GITHUB_TOKEN; no external dependencies.
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS_JSON = os.environ.get("IPA_SOURCE_APPS_JSON") or os.path.join(ROOT, "apps.json")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
STARRED_USER = os.environ.get("IPA_SOURCE_USER", "capbeard")
SYNC_MEMBERSHIP = os.environ.get("IPA_SOURCE_SYNC", "1") != "0"

# Curated identity overrides keyed by repo full name. Applied on every run
# (placeholder creation and existing entries) so sync never reverts them.
# bundleIdentifier must be the real ID inside the IPA, name the display name.
APP_OVERRIDES = {
    "capbeard/polaris": {"name": "Polaris", "bundleIdentifier": "app.polaris.ios", "iconURL": "https://polaris.finn199502.workers.dev/apple-touch-icon.png"},
    "jo32/tvbox-silicon": {"name": "映匣 Yingxia", "bundleIdentifier": "com.jo32.yingxia.ios", "iconURL": "https://raw.githubusercontent.com/capbeard/ipa-source/main/icons/yingxia.png"},
}

# Curated apps whose IPA is not a GitHub Release asset (Yingxia ships its
# IPA from its own CDN; GitHub releases only carry the CLI). These are
# exempt from star-based removal and refreshed from the vendor feed.
EXTERNAL_REPOS = {"jo32/tvbox-silicon"}


def apply_overrides(app, full):
    for key, value in APP_OVERRIDES.get(full, {}).items():
        app[key] = value
    return app


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "capbeard-ipa-source-updater",
            **({"Authorization": "Bearer " + TOKEN} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def clean_version(tag, full):
    if full == "lovegaoshi/azusa-player-mobile":
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", tag)
        if m:
            return f"{m.group(1)}.{int(m.group(2))}.{int(m.group(3))}"
    if full == "Provenance-Emu/Provenance":
        return "alpha"
    if full == "mabDc/eso":
        m = re.search(r"(\d+\.\d+\.\d+)", tag)
        return m.group(1) if m else tag
    v = re.sub(r"^ipa-v?", "", tag)
    v = v.lstrip("vV")
    v = re.sub(r"-release$", "", v)
    if full == "a54731037/HG-ios":
        v = re.sub(r"-\d+$", "", v)
    return v


def pick_asset(assets, full):
    ipas = [a for a in assets if a["name"].lower().endswith((".ipa", ".tipa"))]
    if not ipas:
        return None
    if full == "Provenance-Emu/Provenance":
        for a in ipas:
            if a["name"] == "Provenance-iOS.ipa":
                return a
    # Prefer iOS builds, avoid tvOS variants.
    for a in ipas:
        if "tvos" not in a["name"].lower():
            return a
    return ipas[0]


def repo_of(app):
    m = re.search(r"项目主页：https://github\.com/(\S+)", app.get("localizedDescription", ""))
    return m.group(1) if m else None


def latest_ipa_release(full):
    """(release, asset) of the newest non-draft release carrying an IPA.

    Returns None when the repo has no IPA release; raises on API errors so
    callers can tell "no IPA" apart from "could not check".
    """
    for rel in api(f"/repos/{full}/releases?per_page=10"):
        if rel.get("draft"):
            continue
        asset = pick_asset(rel.get("assets", []), full)
        if asset:
            return rel, asset
    return None


def fetch_starred():
    """All starred repos of STARRED_USER; raises if any page fails."""
    repos = []
    page = 1
    while True:
        batch = api(f"/users/{STARRED_USER}/starred?per_page=100&page={page}")
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1


def placeholder_app(repo):
    full = repo["full_name"]
    owner, name = full.split("/", 1)
    desc = (repo.get("description") or "").strip()
    slug = re.sub(r"[^a-z0-9]+", "-", full.lower()).strip("-")
    return apply_overrides({
        "name": name,
        "bundleIdentifier": f"com.capbeard.ipasource.{slug}",
        "developerName": owner,
        "subtitle": desc[:60] if desc else "开源项目，详情看项目主页",
        "localizedDescription": (
            (desc or "一个开源项目，具体功能请点下面链接到项目主页查看。")
            + f"\n\n项目主页：https://github.com/{full}"
        ),
        # Filled in by the version refresh below in the same run.
        "versions": [{"version": "0", "date": "", "downloadURL": "", "size": 0}],
        "iconURL": (repo.get("owner") or {}).get("avatar_url", ""),
        "category": "utilities",
        "tintColor": "#3B82F6",
        "screenshots": ["https://opengraph.githubassets.com/1/" + full],
    }, full)


def sync_membership(src):
    """Add newly starred IPA repos, drop repos no longer starred.

    A failed starred fetch leaves the list untouched; a repo whose
    releases cannot be checked is skipped this run, never removed.
    """
    try:
        starred = fetch_starred()
    except Exception as e:
        print(f"WARN starred fetch failed, keeping app list: {e}", file=sys.stderr)
        return
    starred_names = {r["full_name"] for r in starred}
    kept = []
    for app in src["apps"]:
        full = repo_of(app)
        if full and full not in starred_names and full not in EXTERNAL_REPOS:
            print(f"removed (no longer starred): {full}")
        else:
            kept.append(app)
    src["apps"] = kept
    known = {repo_of(app) for app in kept}
    for repo in starred:
        full = repo["full_name"]
        if full in known:
            continue
        try:
            found = latest_ipa_release(full)
        except Exception as e:
            print(f"WARN {full}: {e}", file=sys.stderr)
            continue
        if found:
            src["apps"].append(placeholder_app(repo))
            print(f"added (newly starred IPA repo): {full}")


def refresh_yingxia(app):
    """Update the Yingxia entry from the vendor release feed.

    Returns a change note or None; raises on fetch/verify failure so the
    caller keeps the existing entry untouched.
    """
    req = urllib.request.Request(
        "https://yingxia.getmegaportal.com/releases.json",
        headers={"User-Agent": "capbeard-ipa-source-updater"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        latest = json.load(r)["releases"][0]
    version = latest["version"]
    build = latest.get("build")
    url = (
        f"https://download.getmegaportal.com/yingxia/{version}"
        f"/Yingxia-{version}-ios.ipa"
    )
    # Verify the IPA link and learn its size without downloading it.
    probe = urllib.request.Request(
        url,
        headers={
            "User-Agent": "capbeard-ipa-source-updater",
            "Range": "bytes=0-0",
        },
    )
    with urllib.request.urlopen(probe, timeout=30) as r:
        if r.status not in (200, 206):
            raise RuntimeError(f"IPA probe HTTP {r.status}")
        size = 0
        cr = r.headers.get("Content-Range", "")
        m = re.search(r"/(\d+)$", cr)
        if m:
            size = int(m.group(1))
        elif r.headers.get("Content-Length"):
            size = int(r.headers["Content-Length"])
    date = latest.get("date") or ""
    if len(date) == 10:
        date += "T00:00:00Z"
    notes = "\n".join(
        f"- {f.get('title', {}).get('zh-Hans', '')}："
        f"{f.get('detail', {}).get('zh-Hans', '')}"
        for f in latest.get("features", [])
        if f.get("title", {}).get("zh-Hans")
    )
    old = app["versions"][0]
    new = {
        "version": version,
        "buildVersion": str(build) if build else "",
        "date": date,
        "downloadURL": url,
        "size": size or old.get("size") or 0,
        "localizedDescription": notes
        or "项目主页：https://github.com/jo32/tvbox-silicon",
    }
    app["versions"] = [new]
    desc = app.get("localizedDescription", "").split("\n\n【最新版更新内容】")[0]
    if notes:
        desc += f"\n\n【最新版更新内容】\n{notes[:1500]}"
    app["localizedDescription"] = desc
    if old.get("downloadURL") != url or old.get("version") != version:
        return f"{app['name']} {old.get('version')} -> {version}"
    return None


def main():
    with open(APPS_JSON, encoding="utf-8") as f:
        src = json.load(f)
    if SYNC_MEMBERSHIP:
        sync_membership(src)
    changed = []
    news = []
    for app in src["apps"]:
        full = repo_of(app)
        if not full:
            continue
        apply_overrides(app, full)
        if full in EXTERNAL_REPOS:
            try:
                note = refresh_yingxia(app)
                if note:
                    changed.append(note)
            except Exception as e:
                print(f"WARN {full} external refresh: {e}", file=sys.stderr)
            continue
        try:
            desc = (api(f"/repos/{full}").get("description") or "").strip()
            if desc:
                app["subtitle"] = desc[:60]
                # Keep the long description head in sync too: replace the
                # curated first paragraph, keep homepage/release markers.
                ld = app.get("localizedDescription", "")
                m = re.search(r"项目主页：https://github\.com/\S+", ld)
                tail = ld[m.start():] if m else f"项目主页：https://github.com/{full}"
                app["localizedDescription"] = desc + "\n\n" + tail
        except Exception as e:
            print(f"WARN {full} description: {e}", file=sys.stderr)
        try:
            releases = api(f"/repos/{full}/releases?per_page=10")
        except Exception as e:
            print(f"WARN {full}: {e}", file=sys.stderr)
            releases = []
        latest = None
        for rel in releases:
            if rel.get("draft"):
                continue
            asset = pick_asset(rel.get("assets", []), full)
            if asset:
                latest = (rel, asset)
                break
        if latest:
            rel, asset = latest
            version = clean_version(rel["tag_name"], full)
            old = app["versions"][0]
            notes = (rel.get("body") or "").strip()
            if len(notes) > 3000:
                notes = notes[:3000] + "\n…（更新内容较长，完整版见 Release 页面）"
            new = {
                "version": version,
                "date": rel.get("published_at") or "",
                "downloadURL": asset["browser_download_url"],
                "size": asset.get("size") or 0,
                "localizedDescription": notes
                or f"项目主页：https://github.com/{full}",
            }
            if old.get("downloadURL") != new["downloadURL"] or old.get("version") != version:
                changed.append(f"{app['name']} {old.get('version')} -> {version}")
            app["versions"] = [new]
            # Keep description release link current, and append the latest
            # release notes under a marker (replaced on every run).
            desc = re.sub(
                r"当前 Release：\S+",
                "当前 Release：" + rel["html_url"],
                app.get("localizedDescription", ""),
            )
            desc = desc.split("\n\n【最新版更新内容】")[0]
            if notes:
                short = notes if len(notes) <= 1500 else notes[:1500] + "\n…"
                desc += f"\n\n【最新版更新内容】\n{short}"
            app["localizedDescription"] = desc
            news.append(
                {
                    "appID": app["bundleIdentifier"],
                    "title": f"{app['name']} {version} · {new['date']}",
                    "identifier": full.replace("/", "-") + "-release-" + rel["tag_name"],
                    "caption": app.get("subtitle", ""),
                    "date": rel.get("published_at"),
                    "tintColor": app.get("tintColor", "#3B82F6"),
                    "imageURL": "https://opengraph.githubassets.com/1/" + full,
                    "notify": True,
                    "url": rel["html_url"],
                }
            )
        else:
            print(f"WARN {full}: no IPA release found, keeping existing entry", file=sys.stderr)
    # No source news: Getipa's layout puts news above the app list, and the
    # owner wants apps first, so announcements are omitted entirely.
    # A just-added placeholder whose refresh failed has no download URL
    # yet; leave it out this run rather than publish a broken entry.
    src["apps"] = [
        app
        for app in src["apps"]
        if app.get("versions") and app["versions"][0].get("downloadURL")
    ]
    src.pop("news", None)
    if "subtitle" in src:
        src["subtitle"] = re.sub(
            r"（\d+ 个）", f"（{len(src['apps'])} 个）", src["subtitle"]
        )
    with open(APPS_JSON, "w", encoding="utf-8") as f:
        json.dump(src, f, ensure_ascii=False, indent=2)
        f.write("\n")
    # LCSign/ESign flat format: LCSign reads versionDate (full ISO 8601) for
    # its "updated today" state and does not surface AltSource category or
    # date-only values, so publish the same apps in its native shape too.
    cat_zh = {
        "entertainment": "影音娱乐",
        "utilities": "实用工具",
        "games": "游戏",
        "developer": "开发工具",
    }
    lc_apps = []
    # LCSign shows no per-app updated badge or category label, so carry both
    # in the subtitle prefix. "Today" is the owner's timezone (UTC+7).
    import datetime

    today_vn = (
        datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=7)
    ).date()
    for app in src["apps"]:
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
        cat = cat_zh.get(app.get("category", ""), "其他")
        prefix = f"【今日更新 · {cat}】" if updated_today else f"【{cat}】"
        lc_apps.append(
            {
                "name": app["name"],
                "type": "1",
                "bundleIdentifier": app["bundleIdentifier"],
                "developerName": app.get("developerName", ""),
                "version": v["version"],
                "versionDate": date,
                "versionDescription": v.get("localizedDescription", ""),
                "subtitle": prefix + app.get("subtitle", ""),
                "localizedDescription": prefix + app.get("localizedDescription", ""),
                "category": cat,
                "lock": "0",
                "downloadURL": v["downloadURL"],
                "isLanZouCloud": "0",
                "iconURL": app.get("iconURL", ""),
                "tintColor": app.get("tintColor", "#3B82F6").lstrip("#"),
                "size": str(v.get("size") or 0),
                "screenshots": app.get("screenshots", []),
            }
        )
    # Newest first so today's updates sit at the top in LCSign.
    lc_apps.sort(key=lambda a: a["versionDate"], reverse=True)
    lc = {
        "name": src.get("name", "ipa-source"),
        "identifier": "capbeard.ipa-source",
        "sourceURL": "https://raw.githubusercontent.com/capbeard/ipa-source/main/lcsign.json",
        "sourceicon": src.get("iconURL", ""),
        "iconURL": src.get("iconURL", ""),
        "message": src.get("description", ""),
        "apps": lc_apps,
    }
    with open(os.path.join(ROOT, "lcsign.json"), "w", encoding="utf-8") as f:
        json.dump(lc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("changed:", "; ".join(changed) if changed else "none")


if __name__ == "__main__":
    main()
