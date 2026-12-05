#!/usr/bin/env python3
"""Submit DesignRenderLab URLs to IndexNow (Bing, Yandex and partners).

    python3 scripts/ping_indexnow.py                       # every URL in sitemap.xml
    python3 scripts/ping_indexnow.py /posts/new-post/      # one path, host filled in
    python3 scripts/ping_indexnow.py https://designrenderlab.github.io/ /posts/x/
    python3 scripts/ping_indexnow.py --dry-run /posts/x/   # show the payload, send nothing

Run it right after `git push org main` has gone live: IndexNow is how Bing learns
a page changed without waiting for its next crawl. Exit code 0 means the API
answered 200 (URLs accepted) or 202 (accepted, key validation still running).

The key file a9e5fdf7b8e59778ff87ded961f52625.txt sits in the site root, so
keyLocation is https://designrenderlab.github.io/a9e5fdf7b8e59778ff87ded961f52625.txt
and it must already be live — the script fetches it first and stops if it is
missing, because a ping without a reachable key is rejected with 403.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = os.environ.get("SITE_URL", "https://designrenderlab.github.io").rstrip("/")
HOST = re.sub(r"^https?://", "", SITE_URL).split("/")[0]
KEY = "a9e5fdf7b8e59778ff87ded961f52625"
KEY_FILE = f"{KEY}.txt"
KEY_LOCATION = f"{SITE_URL}/{KEY_FILE}"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
USER_AGENT = "DesignRenderLab-IndexNow/1.0 (+https://designrenderlab.github.io/)"


def sitemap_urls() -> list[str]:
    path = os.path.join(ROOT, "sitemap.xml")
    with open(path, encoding="utf-8") as fh:
        return re.findall(r"<loc>\s*(.*?)\s*</loc>", fh.read())


def normalize(items: list[str]) -> list[str]:
    urls, seen = [], set()
    for item in items:
        url = item if item.startswith("http") else f"{SITE_URL}/{item.lstrip('/')}"
        if not url.startswith(SITE_URL):
            raise SystemExit(f"URL outside this site: {url} (site is {SITE_URL})")
        url = url.rstrip("/") + "/" if not url.endswith((".xml", ".html", ".txt")) else url
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def check_key() -> bool:
    """The key file has to answer on the live site before any ping is worth sending."""
    try:
        req = urllib.request.Request(KEY_LOCATION, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8", "replace").strip()
        if body != KEY:
            print(f"  ! {KEY_LOCATION} is live but its content does not match the key (got: {body[:60]!r})")
            return False
        print(f"  key file OK: {KEY_LOCATION}")
        return True
    except urllib.error.HTTPError as e:
        print(f"  ! key file not reachable: {KEY_LOCATION} -> HTTP {e.code}")
    except Exception as e:  # noqa: BLE001 - report whatever stopped the check
        print(f"  ! key file not reachable: {KEY_LOCATION} -> {e}")
    return False


def submit(urls: list[str], endpoint: str) -> int:
    payload = json.dumps(
        {"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION, "urlList": urls},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            code, body = r.status, r.read().decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read().decode("utf-8", "replace").strip()
    except Exception as e:  # noqa: BLE001
        print(f"  IndexNow request failed: {e}")
        return 1

    print(f"  IndexNow -> HTTP {code}" + (f" {body}" if body else ""))
    if code in (200, 202):
        print(f"  submitted {len(urls)} URL(s):")
        for u in urls:
            print(f"    {u}")
        return 0
    hint = {
        400: "bad request — check the JSON payload",
        403: "key rejected — the key file is not live at keyLocation yet",
        422: "URLs do not belong to the host, or the key does not match",
        429: "too many requests — wait before pinging again",
    }.get(code, "unexpected response")
    print(f"  {hint}")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Submit URLs to IndexNow.")
    ap.add_argument("urls", nargs="*", help="paths or full URLs; default is every URL in sitemap.xml")
    ap.add_argument("--dry-run", action="store_true", help="print the payload without sending it")
    ap.add_argument("--skip-key-check", action="store_true", help="do not fetch the live key file first")
    args = ap.parse_args()

    urls = normalize(args.urls or sitemap_urls())
    if not urls:
        print("Nothing to submit.")
        return 1

    print(f"IndexNow: {len(urls)} URL(s) for {HOST}")
    if args.dry_run:
        print(json.dumps({"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION, "urlList": urls}, indent=2))
        return 0

    if not args.skip_key_check and not check_key():
        print("Stopping: the key file must be live before pinging.")
        return 1
    return submit(urls, INDEXNOW_ENDPOINT)


if __name__ == "__main__":
    sys.exit(main())
