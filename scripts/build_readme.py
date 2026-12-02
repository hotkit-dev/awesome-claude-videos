#!/usr/bin/env python3
"""Build README.md and prompts/*.md from data/videos.json.

data/videos.json is the only source of truth. To add an entry, edit the JSON
and run this script; never edit README.md or prompts/ by hand.

  python3 scripts/build_readme.py            # validate + write files
  python3 scripts/build_readme.py --check    # validate + fail if files are stale (CI)
  python3 scripts/build_readme.py --check-links   # also request every hotkit.dev link
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data' / 'videos.json'
README = ROOT / 'README.md'
PROMPTS = ROOT / 'prompts'

SITE = 'https://hotkit.dev'
UTM = 'utm_source=github&utm_medium=referral&utm_campaign=awesome-claude-videos'
INLINE_PROMPT_MAX = 300
PROMPT_STATUSES = {'shared', 'not_shared', 'elsewhere'}
POST_URL = re.compile(r'^https://x\.com/[A-Za-z0-9_]{1,15}/status/\d+$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def utm(url):
    return url + ('&' if '?' in url else '?') + UTM


def num(n):
    return '—' if n is None else f'{n:,}'


def duration(s):
    return '—' if not s else f'{s // 60}:{s % 60:02d}'


def anchor(text):
    a = re.sub(r'[^\w\- ]', '', text.lower()).strip().replace(' ', '-')
    return a


def validate(doc):
    errors = []
    cats = {c['slug'] for c in doc['categories']}
    ids = set()
    for v in doc['videos']:
        vid = v.get('id', '?')
        for key in ('id', 'title', 'category', 'model', 'creator', 'post_url', 'posted_at', 'stats', 'prompt', 'verified_at'):
            if key not in v:
                errors.append(f'{vid}: missing {key}')
        if vid in ids:
            errors.append(f'{vid}: duplicate id')
        ids.add(vid)
        if v.get('category') not in cats:
            errors.append(f'{vid}: unknown category {v.get("category")}')
        if v.get('model') not in doc['models']:
            errors.append(f'{vid}: unknown model {v.get("model")} (only Claude models are listed)')
        if not POST_URL.match(v.get('post_url', '')):
            errors.append(f'{vid}: post_url must be a plain x.com status link')
        for key in ('posted_at', 'verified_at'):
            if not DATE.match(v.get(key) or ''):
                errors.append(f'{vid}: {key} must be YYYY-MM-DD')
        s = v.get('stats', {})
        if any(s.get(k) is not None for k in ('views', 'likes', 'bookmarks')) and not (s.get('source') and s.get('read_at')):
            errors.append(f'{vid}: stats need a source and read_at, or leave the numbers null')
        p = v.get('prompt', {})
        if p.get('status') not in PROMPT_STATUSES:
            errors.append(f'{vid}: prompt.status must be one of {sorted(PROMPT_STATUSES)}')
        if p.get('status') == 'shared' and not (p.get('text') and p.get('source_url')):
            errors.append(f'{vid}: a shared prompt needs text and source_url')
        for key in ('remake_url', 'skill_url'):
            u = v.get('hotkit', {}).get(key)
            prefixes = (f'{SITE}/hot/', f'{SITE}/skills/') if key == 'remake_url' else (f'{SITE}/skills/',)
            if u and (not u.startswith(prefixes) or u.endswith('/') or '?' in u):
                errors.append(f'{vid}: hotkit.{key} must use a final /hot/<slug> or /skills/<slug> URL')
    return errors


def prompt_file(v, model_name):
    p = v['prompt']
    h = v['creator']['handle']
    lines = [
        f'# {v["title"]}',
        '',
        f'- Creator: [@{h}](https://x.com/{h})',
        f'- Original post: {v["post_url"]}',
        f'- Model: {model_name}',
        f'- Prompt source: {p["source"]} by @{h}, {p["source_url"]}',
    ]
    if p.get('note'):
        lines.append(f'- Note: {p["note"]}')
    if v['hotkit'].get('remake_url'):
        lines.append(f'- Remake to compare: {utm(v["hotkit"]["remake_url"])}')
    lines += [
        '',
        f'The prompt below is quoted exactly as @{h} published it. Copyright stays with the creator; it is not covered by this repository\'s CC0 dedication.',
        '',
        '## Prompt',
        '',
        '````text',
        p['text'],
        '````',
        '',
    ]
    return '\n'.join(lines)


def entry(v, models):
    h = v['creator']['handle']
    s = v['stats']
    p = v['prompt']
    hot = v.get('hotkit', {})
    out = [f'### {v["title"]}', '']
    meta = [f'[@{h}]({v["post_url"]})', v['posted_at'], duration(v.get('duration_s')), models[v['model']]]
    if v.get('tools'):
        meta.append('with ' + ', '.join(v['tools']))
    out.append(' · '.join(meta) + '  ')
    read = s.get('read_at', '')[:10] or '—'
    out.append(f'Views {num(s.get("views"))} · Likes {num(s.get("likes"))} · Bookmarks {num(s.get("bookmarks"))} '
               f'<sub>(X, read {read})</sub>  ')
    links = [f'**[Original post]({v["post_url"]})**']
    if hot.get('remake_url'):
        links.append(f'[Compare with the remake on Hotkit]({utm(hot["remake_url"])})')
    if hot.get('skill_url'):
        links.append(f'[Reusable skill pack]({utm(hot["skill_url"])})')
    out.append(' · '.join(links))
    out.append('')
    if p['status'] == 'shared':
        src = f'[{p["source"]}]({p["source_url"]})'
        if len(p['text']) <= INLINE_PROMPT_MAX and '\n' not in p['text']:
            out.append(f'Prompt by @{h} ({src}):')
            out.append('')
            out.append(f'> {p["text"]}')
        else:
            out.append(f'Prompt by @{h} ({src}): [full text, {len(p["text"]):,} characters](prompts/{v["id"]}.md)')
    elif p['status'] == 'elsewhere':
        out.append('Prompt: shared by the creator outside the post, see the original post.')
    else:
        out.append('Prompt: not shared.')
    if p.get('note'):
        out += ['', f'<sub>{p["note"]}</sub>']
    out.append('')
    return '\n'.join(out)


def build(doc):
    models = doc['models']
    videos = doc['videos']
    cats = doc['categories']
    by_cat = {c['slug']: sorted([v for v in videos if v['category'] == c['slug']],
                                key=lambda v: -(v['stats'].get('views') or 0)) for c in cats}
    shared = [v for v in videos if v['prompt']['status'] == 'shared']
    remakes = [v for v in videos if v.get('hotkit', {}).get('remake_url')]
    read_dates = sorted({v['stats']['read_at'][:10] for v in videos if v['stats'].get('read_at')})
    gallery = utm(f'{SITE}/hot')
    badge = lambda label, msg, color: f'https://img.shields.io/badge/{label}-{msg}-{color}'

    md = [
        '<!-- Generated from data/videos.json by scripts/build_readme.py. Do not edit by hand. -->',
        '',
        '# Awesome Claude Videos',
        '',
        '[![Awesome](https://awesome.re/badge.svg)](https://awesome.re) '
        f'[![Videos]({badge("videos", len(videos), "d97757")})](#contents) '
        f'[![Prompts]({badge("creator%20prompts", len(shared), "2f6feb")})](prompts/) '
        f'[![License: CC0-1.0]({badge("list", "CC0--1.0", "lightgrey")})](LICENSE) '
        f'[![Remakes on hotkit.dev]({badge("remakes", "hotkit.dev", "111111")})]({gallery})',
        '',
        '> Popular videos made with Claude (Opus 5.5, Fable 5.5, Claude Code), the prompts their creators published, '
        f'and remakes you can compare side by side on [hotkit.dev]({gallery}).',
        '',
        f'- **{len(videos)} videos**, every one checked by opening the original post. Only videos the creator says were made with Claude.',
        f'- **{len(shared)} creator prompts**, quoted word for word with a link to where the creator posted them. If a creator did not share a prompt, the entry says so.',
        f'- **{len(remakes)} remakes** on Hotkit so far, built from the same idea with a reusable skill pack. More are added as they ship.',
        f'- Views, likes and bookmarks are public X counts read on {", ".join(read_dates)}. They keep moving; check the post for today\'s number.',
        '- We link to the original posts only. No video is embedded or re-hosted here.',
        '',
        f'**[See originals next to their remakes on hotkit.dev →]({gallery})**',
        '',
        '## Contents',
        '',
    ]
    for c in cats:
        md.append(f'- [{c["name"]}](#{anchor(c["name"])}) ({len(by_cat[c["slug"]])})')
    md += [
        '- [How to use a prompt](#how-to-use-a-prompt)',
        '- [Contributing](#contributing)',
        '- [Credits and removal requests](#credits-and-removal-requests)',
        '- [License](#license)',
        '',
    ]
    for c in cats:
        md += [f'## {c["name"]}', '', f'{c["blurb"]}', '']
        for v in by_cat[c['slug']]:
            md.append(entry(v, models))
    md += [
        '## How to use a prompt',
        '',
        '1. Open the original post first. The prompt makes more sense once you have seen the result.',
        '2. Copy the prompt and give it to Claude (Claude Code, the Claude app, or any agent running a Claude model). '
        'Keep the creator\'s model and effort settings if they mention them.',
        '3. Ask for the result as a single HTML file you can open in a browser, then screen-record it if you want a video. '
        'Blender and Three.js prompts need those tools installed.',
        f'4. To skip the trial and error, use the skill pack linked from an entry. Each one is on [hotkit.dev]({utm(SITE + "/skills")}) '
        'and installs into your agent.',
        '',
        'Many great videos never had their prompt published. For those we link the post and write "not shared"; we do not guess or rewrite prompts.',
        '',
        '## Contributing',
        '',
        'Found a Claude video that belongs here? Read [CONTRIBUTING.md](CONTRIBUTING.md), add one object to '
        '[`data/videos.json`](data/videos.json), run `python3 scripts/build_readme.py`, and open a pull request. '
        'You can also open an issue with just the link.',
        '',
        '## Credits and removal requests',
        '',
        'Every video and prompt belongs to its creator, credited and linked in each entry. '
        'If you made one of these videos and want the entry changed or removed, open an issue or email hello@hotkit.dev. '
        'We act on removal requests within 72 hours, without asking for a reason.',
        '',
        '"Claude", "Opus" and "Fable" are trademarks of Anthropic. This list is independent and is not affiliated with or endorsed by Anthropic.',
        '',
        '## License',
        '',
        'The list itself (titles, categories, dates, counts, links and the code in `scripts/`) is dedicated to the public domain under '
        '[CC0 1.0](LICENSE). Use it however you like; a link back is appreciated but not required.',
        '',
        'Prompts are not covered by CC0. Each prompt is quoted from its creator\'s public post, and copyright stays with that creator.',
        '',
        f'Maintained by [Hotkit]({utm(SITE + "/")}).',
        '',
    ]
    files = {README: '\n'.join(md)}
    for v in shared:
        files[PROMPTS / f'{v["id"]}.md'] = prompt_file(v, models[v['model']])
    return files


def check_links(doc):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    urls = sorted(set(re.findall(r'https://hotkit\.dev[^\s)<>]+', build(doc)[README])))
    bad = []
    for u in urls:
        try:
            req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'awesome-claude-videos-linkcheck'})
            code = opener.open(req, timeout=15).status
        except Exception as e:
            code = getattr(e, 'code', type(e).__name__)
        if code != 200:
            bad.append(f'{u} -> {code}')
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='fail if README.md or prompts/ are out of date')
    ap.add_argument('--check-links', action='store_true', help='request every hotkit.dev link')
    args = ap.parse_args()

    doc = json.loads(DATA.read_text(encoding='utf-8'))
    errors = validate(doc)
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        sys.exit(1)
    files = build(doc)
    expected = {p.name for p in files if p.parent == PROMPTS}
    stray = [p for p in PROMPTS.glob('*.md') if p.name not in expected]

    if args.check:
        stale = [str(p.relative_to(ROOT)) for p, text in files.items() if not p.exists() or p.read_text(encoding='utf-8') != text]
        stale += [str(p.relative_to(ROOT)) for p in stray]
        if stale:
            print('Out of date, run python3 scripts/build_readme.py:\n  ' + '\n  '.join(stale), file=sys.stderr)
            sys.exit(1)
    else:
        PROMPTS.mkdir(exist_ok=True)
        for p in stray:
            p.unlink()
        for p, text in files.items():
            p.write_text(text, encoding='utf-8')
        print(f'{len(doc["videos"])} videos, {len(files) - 1} prompt files written')

    if args.check_links:
        bad = check_links(doc)
        if bad:
            print('Broken hotkit.dev links:\n  ' + '\n  '.join(bad), file=sys.stderr)
            sys.exit(1)
        print('All hotkit.dev links return 200')


if __name__ == '__main__':
    main()
