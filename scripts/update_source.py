#!/usr/bin/env python3
"""Refresh apps.json from each project's latest GitHub Release (incl. prereleases).

Metadata (icon, description, category, screenshots) is preserved from the
existing apps.json; only version/date/downloadURL/size and news are updated.
Runs in GitHub Actions with GITHUB_TOKEN; no external dependencies.
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS_JSON = os.path.join(ROOT, "apps.json")
TOKEN = os.environ.get("GITHUB_TOKEN", "")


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
    v = tag.lstrip("vV")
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


def main():
    with open(APPS_JSON, encoding="utf-8") as f:
        src = json.load(f)
    changed = []
    news = []
    for app in src["apps"]:
        full = repo_of(app)
        if not full:
            continue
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
                "date": (rel.get("published_at") or "")[:10],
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
    src.pop("news", None)
    with open(APPS_JSON, "w", encoding="utf-8") as f:
        json.dump(src, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("changed:", "; ".join(changed) if changed else "none")


if __name__ == "__main__":
    main()
