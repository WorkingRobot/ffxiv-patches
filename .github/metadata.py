#!/usr/bin/env python3
"""Name the newest global version in metadata/global.json from the Lodestone.

Writes files only; the workflow commits.
"""
import argparse, datetime, html, json, os, re, sys, urllib.request

SITE = "https://na.finalfantasyxiv.com"
SLUGS = {"game": "4e9a232b", "ex1": "6b936f08", "ex2": "f29a3eb2",
         "ex3": "859d0e24", "ex4": "1bf99b87", "ex5": "6cfeab11"}

def fetch(path):
    request = urllib.request.Request(SITE + path, headers={"User-Agent": "ffxiv-patches"})
    return urllib.request.urlopen(request, timeout=30).read().decode()

def stamp(time):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ")

def parse(time):
    return datetime.datetime.strptime(time, "%Y-%m-%dT%H:%M:%SZ")

def patch_notes():
    """Patch name to the path of its notes. The log can trail the feed, which only goes back weeks."""
    log = re.findall(r'href="(/lodestone/topics/detail/\w+)/?"[^>]*>Patch ([\d.]+) Notes<',
                     fetch("/lodestone/special/patchnote_log/"))
    feed = re.findall(r'<title>Patch ([\d.]+) Notes</title>.*?href="%s(/lodestone/topics/detail/\w+)"' % SITE,
                      fetch("/lodestone/news/topics.xml"), re.S)
    return {name: path for path, name in log} | dict(feed)

def published(path):
    seconds = re.search(r'news__detail.*?ldst_strftime\((\d+)', fetch(path), re.S).group(1)
    return stamp(datetime.datetime.fromtimestamp(int(seconds), datetime.timezone.utc))

def tagline(name):
    page = re.search(r'href="(/\w+/patch_%s/)"' % name.replace(".", "_"),
                     fetch("/lodestone/special/patchnote_log/"))
    title = page and re.search(r"<title>[^<]*Patch %s ([^<|]+)" % re.escape(name), fetch(page.group(1)))
    return html.unescape(title.group(1)).strip() if title else None

def update_news(after):
    """The first "FINAL FANTASY XIV Updated" post since the given time."""
    posts = re.findall(r'<title>FINAL FANTASY XIV Updated[^<]*</title>.*?href="(%s/lodestone/news/detail/\w+)"'
                       r'.*?<published>([^<]+)' % SITE, fetch("/lodestone/news/news.xml"), re.S)
    return min(((time, url) for url, time in posts if parse(time) >= after), default=(None, None))[1]

def hotfix(names):
    last = next(reversed(names))
    base, _, count = last.partition("x")
    return f"{base}x{int(count or 0) + 1}"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=".")
    args = ap.parse_args()

    repos = {ex: json.load(open(os.path.join(args.path, "repos", f"{slug}.json")))
             for ex, slug in SLUGS.items()}
    path = os.path.join(args.path, "metadata", "global.json")
    doc = json.load(open(path))
    patches, version = doc["patches"], repos["game"]["latest"]

    if version not in patches:
        names = [p["version"] for p in patches.values()]
        notes = patch_notes()
        unseen = [n for n in notes if n not in names and float(n) > float(names[-1].partition("x")[0])]
        if len(unseen) > 1:
            print(f"::warning::{version} could be any of {unseen}, add the older ones by hand")
        name = max(unseen, key=float, default=None)
        patches[version] = {
            "version": name or hotfix(names),
            "tagline": tagline(name) if name else None,
            "released": published(notes[name]) if name else None,
            "lodestone": None,
            "patch_notes": SITE + notes[name] if name else None,
            "repositories": {ex: repo["latest"] for ex, repo in repos.items()},
        }
        print(f"{version} is {patches[version]['version']}")
    elif patches[version]["lodestone"]:
        return 0

    found = parse(repos["game"]["patches"][version]["discovered"]["at"])
    patches[version]["lodestone"] = update_news(found - datetime.timedelta(hours=12))
    with open(path, "w") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())
