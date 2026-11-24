"""Tell search engines the website changed, through IndexNow (stdlib only).

    python tools/indexnow.py            once the site is live: submits every page in its sitemap
    python tools/indexnow.py --dry-run  prints what it would submit, without sending it

Bing, Yandex, Naver, Seznam and Yep share IndexNow submissions, and ChatGPT's search draws on Bing, so a page
submitted here gets crawled in hours instead of waiting for the next crawl. The key isn't a secret: IndexNow checks it
by fetching site/<KEY>.txt from the site itself, which also limits submissions to pages at or under that file's folder.
The Website workflow runs this after each deploy."""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

KEY = "94eb1f645d2e36e89fc4c8789bd3fda2"
ENDPOINT = "https://api.indexnow.org/indexnow"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def site_url():
    # tools/site.py can't be imported by name: it would be Python's own `site` module
    spec = importlib.util.spec_from_file_location("site_build", os.path.join(ROOT, "tools", "site.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.URL


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "betterwebwork-indexnow"}), timeout=30) as r:
        return r.read().decode("utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=None, help="where the site is served, ending in / (default: tools/site.py's URL)")
    ap.add_argument("--dry-run", action="store_true", help="print the submission instead of sending it")
    a = ap.parse_args()
    url = a.url or site_url()
    url = url if url.endswith("/") else url + "/"
    key_url = url + KEY + ".txt"

    if a.dry_run:
        with open(os.path.join(ROOT, "site", "sitemap.xml"), encoding="utf-8") as f:
            pages = [p.replace("{{site}}", url) for p in re.findall(r"<loc>(.*?)</loc>", f.read())]
    else:
        # Pages can take a minute to go live after the deploy step finishes; the key file shows when it has
        for attempt in range(10):
            try:
                if get(key_url).strip() == KEY:
                    break
            except OSError:
                pass
            time.sleep(15)
        else:
            sys.exit(f"{key_url} isn't serving the key, so IndexNow would refuse the submission")
        pages = re.findall(r"<loc>(.*?)</loc>", get(url + "sitemap.xml"))

    body = {"host": urllib.parse.urlparse(url).hostname, "key": KEY, "keyLocation": key_url, "urlList": pages}
    if a.dry_run:
        print(json.dumps(body, indent=2))
        return
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"IndexNow: {r.status} for {len(pages)} pages")
    except urllib.error.HTTPError as e:
        sys.exit(f"IndexNow refused it: {e.code} {e.read().decode('utf-8', 'replace')[:300]}")


if __name__ == "__main__":
    main()
