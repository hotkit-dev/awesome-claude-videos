#!/usr/bin/env python3
"""Re-read views, likes and bookmarks for every entry and write them into data/videos.json.

Reads public post data through api.fxtwitter.com (no login). A post that can't be
read keeps its old numbers and is reported; it may have been deleted, so check it
by hand before the next release. Run build_readme.py afterwards.
"""
import datetime
import json
import sys
import time
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data' / 'videos.json'
TZ = datetime.timezone(datetime.timedelta(hours=8))


def fetch(post_url):
    api = post_url.replace('https://x.com/', 'https://api.fxtwitter.com/')
    req = urllib.request.Request(api, headers={'User-Agent': 'awesome-claude-videos-stats'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)['tweet']


def main():
    doc = json.loads(DATA.read_text(encoding='utf-8'))
    failed = []
    for v in doc['videos']:
        try:
            t = fetch(v['post_url'])
        except Exception as e:  # noqa: BLE001
            failed.append(f'{v["id"]}: {e}')
            continue
        v['stats'].update(views=t.get('views'), likes=t.get('likes'), bookmarks=t.get('bookmarks'),
                          source='X public counts (read via api.fxtwitter.com)',
                          read_at=datetime.datetime.now(TZ).strftime('%Y-%m-%dT%H:%M%z'))
        time.sleep(0.5)
    DATA.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{len(doc["videos"]) - len(failed)} refreshed')
    if failed:
        print('Could not read (check by hand):\n  ' + '\n  '.join(failed), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
